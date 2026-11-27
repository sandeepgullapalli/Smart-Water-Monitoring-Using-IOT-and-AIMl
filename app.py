import os
import socket
import asyncio
import json
import random
import time
import io
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Response, Query, BackgroundTasks, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from ml_engine import ml_engine
from pdf_generator import generate_water_report_pdf
import database

# Initialize SQLite database on boot
database.init_db(ml_engine.dataset)

app = FastAPI(title="AquaSense AI - Industrial IoT & AI Water Monitoring")

# GZip compression for high-speed network performance
app.add_middleware(GZipMiddleware, minimum_size=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STREAM_INTERVAL = 0.4
PUBLIC_URL = ""  # Populated dynamically when tunnel is online

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"

PORT = 8000

IOT_NODES = {
    "NODE-01": {
        "name": "Intake Station (River Basin)",
        "location": "Latitude: 28.6139° N, Longitude: 77.2090° E",
        "lat": 28.6139,
        "lng": 77.2090,
        "type": "Raw River Water",
        "status": "ONLINE",
        "telemetry": {
            "ph": 7.45, "Hardness": 185.0, "Solids": 18200.0, "Chloramines": 4.2,
            "Sulfate": 310.0, "Conductivity": 410.0, "Organic_Carbon": 11.5,
            "Trihalomethanes": 45.0, "Turbidity": 3.8, "DO": 7.8, "ORP": 650.0,
            "Temperature": 22.4, "Lead": 0.002, "FlowRate": 1250.0
        },
        "actuators": {"intake_valve": "OPEN", "grit_scraper": "AUTO"},
        "anomaly_mode": None
    },
    "NODE-02": {
        "name": "Coagulation & Flocculation Tank",
        "location": "Treatment Bay 2",
        "lat": 28.6170,
        "lng": 77.2120,
        "type": "Process Tank",
        "status": "ONLINE",
        "telemetry": {
            "ph": 7.10, "Hardness": 190.0, "Solids": 16500.0, "Chloramines": 5.1,
            "Sulfate": 325.0, "Conductivity": 430.0, "Organic_Carbon": 10.2,
            "Trihalomethanes": 52.0, "Turbidity": 2.4, "DO": 7.2, "ORP": 670.0,
            "Temperature": 21.8, "Lead": 0.001, "FlowRate": 1200.0
        },
        "actuators": {"alum_dosing_pump": "AUTO (12 mL/min)", "mixer": "ON (150 RPM)"},
        "anomaly_mode": None
    },
    "NODE-03": {
        "name": "Multi-Stage Rapid Sand Filter",
        "location": "Filtration Complex A",
        "lat": 28.6190,
        "lng": 77.2150,
        "type": "Filtration Unit",
        "status": "ONLINE",
        "telemetry": {
            "ph": 7.25, "Hardness": 178.0, "Solids": 14200.0, "Chloramines": 6.4,
            "Sulfate": 290.0, "Conductivity": 390.0, "Organic_Carbon": 8.1,
            "Trihalomethanes": 58.0, "Turbidity": 1.2, "DO": 8.1, "ORP": 710.0,
            "Temperature": 21.5, "Lead": 0.000, "FlowRate": 1180.0
        },
        "actuators": {"backwash_pump": "OFF", "filter_bed_actuator": "ACTIVE"},
        "anomaly_mode": None
    },
    "NODE-04": {
        "name": "Disinfection & UV Chlorination",
        "location": "Final Sterilization Wing",
        "lat": 28.6210,
        "lng": 77.2180,
        "type": "Sterilization",
        "status": "ONLINE",
        "telemetry": {
            "ph": 7.30, "Hardness": 175.0, "Solids": 13800.0, "Chloramines": 6.8,
            "Sulfate": 285.0, "Conductivity": 385.0, "Organic_Carbon": 7.2,
            "Trihalomethanes": 62.0, "Turbidity": 0.8, "DO": 8.4, "ORP": 750.0,
            "Temperature": 21.0, "Lead": 0.000, "FlowRate": 1150.0
        },
        "actuators": {"uv_lamps": "ON (98% Power)", "chlorine_injector": "AUTO (2.1 mg/L)"},
        "anomaly_mode": None
    },
    "NODE-05": {
        "name": "Municipal Outfall Distribution",
        "location": "District Grid Mains",
        "lat": 28.6240,
        "lng": 77.2210,
        "type": "Distribution Grid",
        "status": "ONLINE",
        "telemetry": {
            "ph": 7.35, "Hardness": 174.0, "Solids": 13900.0, "Chloramines": 6.5,
            "Sulfate": 288.0, "Conductivity": 388.0, "Organic_Carbon": 7.5,
            "Trihalomethanes": 64.0, "Turbidity": 0.9, "DO": 8.3, "ORP": 740.0,
            "Temperature": 21.2, "Lead": 0.000, "FlowRate": 1140.0
        },
        "actuators": {"main_outflow_valve": "OPEN", "booster_pump": "ACTIVE (60 PSI)"},
        "anomaly_mode": None
    }
}

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

manager = ConnectionManager()

async def iot_simulation_loop():
    global STREAM_INTERVAL
    while True:
        await asyncio.sleep(STREAM_INTERVAL)
        
        updated_nodes = {}
        for node_id, node in IOT_NODES.items():
            t = node["telemetry"]
            anom = node.get("anomaly_mode")

            if anom == "ACID_SPILL":
                t["ph"] = round(max(3.2, t["ph"] - random.uniform(0.15, 0.3)), 2)
                t["Conductivity"] += random.uniform(8, 18)
                t["Turbidity"] += random.uniform(0.2, 0.6)
            elif anom == "HIGH_TURBIDITY":
                t["Turbidity"] = round(min(12.5, t["Turbidity"] + random.uniform(0.3, 0.8)), 2)
                t["Solids"] += random.uniform(600, 1500)
            elif anom == "CHEMICAL_SPILL":
                t["Trihalomethanes"] = round(min(135.0, t["Trihalomethanes"] + random.uniform(2, 6)), 1)
                t["Chloramines"] = round(min(14.0, t["Chloramines"] + random.uniform(0.2, 0.5)), 1)
                t["Organic_Carbon"] += random.uniform(0.5, 1.2)
            elif anom == "SENSOR_DRIFT":
                t["ph"] = round(min(11.8, t["ph"] + random.uniform(0.1, 0.2)), 2)
                t["ORP"] = round(max(200.0, t["ORP"] - random.uniform(10, 20)), 1)
            else:
                t["ph"] = round(max(6.2, min(8.8, t["ph"] + random.uniform(-0.02, 0.02))), 2)
                t["Turbidity"] = round(max(0.4, min(4.8, t["Turbidity"] + random.uniform(-0.02, 0.02))), 2)
                t["Solids"] = round(max(5000, min(35000, t["Solids"] + random.uniform(-80, 80))), 1)
                t["Chloramines"] = round(max(1.5, min(9.0, t["Chloramines"] + random.uniform(-0.03, 0.03))), 2)
                t["DO"] = round(max(4.0, min(10.0, t["DO"] + random.uniform(-0.02, 0.02))), 2)
                t["Conductivity"] = round(max(250, min(600, t["Conductivity"] + random.uniform(-1.5, 1.5))), 1)
                t["ORP"] = round(max(550, min(820, t["ORP"] + random.uniform(-2, 2))), 1)
                t["Temperature"] = round(max(18.0, min(28.0, t["Temperature"] + random.uniform(-0.05, 0.05))), 1)

            ai_res = ml_engine.predict_sample(t)
            
            updated_nodes[node_id] = {
                "name": node["name"],
                "location": node["location"],
                "lat": node["lat"],
                "lng": node["lng"],
                "type": node["type"],
                "status": node["status"],
                "telemetry": t,
                "actuators": node["actuators"],
                "anomaly_mode": node["anomaly_mode"],
                "ai_prediction": ai_res
            }

        payload = {
            "timestamp": time.strftime("%H:%M:%S"),
            "nodes": updated_nodes
        }
        await manager.broadcast(payload)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(iot_simulation_loop())

# --- AUTHENTICATION & LOGIN APIS ---

@app.get("/api/auth/accounts")
def get_auth_accounts():
    """Returns list of pre-configured accounts and their roles for quick sign-in."""
    return database.list_system_accounts()

@app.post("/api/auth/login")
async def login_user(request: Request):
    """Authenticates user with username & password."""
    try:
        body = await request.json()
        username = body.get("username", "").strip()
        password = body.get("password", "").strip()
        client_ip = request.client.host if request.client else "unknown"

        user = database.verify_user(username, password)
        if user:
            database.log_login_event(username, client_ip, "SUCCESS")
            token = f"AQ-SEC-{user['role'].upper()}-{int(time.time())}-{random.randint(1000, 9999)}"
            return {
                "status": "SUCCESS",
                "message": f"Welcome, {user['full_name']}! Authentication successful.",
                "token": token,
                "user": user
            }
        else:
            database.log_login_event(username, client_ip, "FAILED")
            return JSONResponse(status_code=401, content={
                "status": "FAILED",
                "message": "Invalid username or password. Check role credentials."
            })
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "ERROR", "message": str(e)})

@app.post("/api/auth/register")
async def register_account(request: Request):
    """Registers a new industrial user account."""
    try:
        body = await request.json()
        username = body.get("username", "").strip()
        password = body.get("password", "").strip()
        full_name = body.get("full_name", "").strip()
        role = body.get("role", "operator").strip().lower()
        designation = body.get("designation", "Plant Quality Operator").strip()

        if not username or not password or not full_name:
            return JSONResponse(status_code=400, content={"status": "FAILED", "message": "Username, password, and full name are required."})

        success, res = database.register_user(username, password, full_name, role, designation)
        if success:
            token = f"AQ-SEC-{role.upper()}-{int(time.time())}-{random.randint(1000, 9999)}"
            client_ip = request.client.host if request.client else "unknown"
            database.log_login_event(username, client_ip, "REGISTER_SUCCESS")
            return {
                "status": "SUCCESS",
                "message": f"Account created! Welcome, {full_name}.",
                "token": token,
                "user": res
            }
        else:
            return JSONResponse(status_code=400, content={"status": "FAILED", "message": res})
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "ERROR", "message": str(e)})

@app.post("/api/auth/logout")
async def logout_user(request: Request):
    try:
        body = await request.json()
        username = body.get("username", "anonymous")
        client_ip = request.client.host if request.client else "unknown"
        database.log_login_event(username, client_ip, "LOGOUT")
        return {"status": "SUCCESS", "message": "Logged out successfully"}
    except Exception:
        return {"status": "SUCCESS"}

# --- SYSTEM & TELEMETRY APIS ---

@app.get("/api/network-info")
def get_network_info():
    local_ip = get_local_ip()
    local_url = f"http://{local_ip}:{PORT}"
    localhost_url = f"http://127.0.0.1:{PORT}"
    target_url = PUBLIC_URL if PUBLIC_URL else local_url
    return {
        "local_ip": local_ip,
        "port": PORT,
        "public_url": PUBLIC_URL,
        "local_url": local_url,
        "localhost_url": localhost_url,
        "qr_code_url": f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&data={target_url}&color=0284c7&bgcolor=0b1120"
    }

@app.post("/api/tunnel-update")
def update_public_tunnel(payload: dict):
    """Allows internal script to update the active public tunnel URL."""
    global PUBLIC_URL
    url = payload.get("url")
    if url:
        PUBLIC_URL = url
        return {"status": "SUCCESS", "public_url": PUBLIC_URL}
    return JSONResponse(status_code=400, content={"error": "Missing URL"})

@app.get("/api/nodes")
def get_nodes():
    result = {}
    for node_id, node in IOT_NODES.items():
        ai_res = ml_engine.predict_sample(node["telemetry"])
        result[node_id] = {
            **node,
            "ai_prediction": ai_res
        }
    return result

@app.get("/api/nodes/{node_id}")
def get_single_node(node_id: str):
    if node_id not in IOT_NODES:
        return JSONResponse(status_code=404, content={"error": "Node not found"})
    node = IOT_NODES[node_id]
    ai_res = ml_engine.predict_sample(node["telemetry"])
    return {
        **node,
        "ai_prediction": ai_res
    }

@app.post("/api/inject-anomaly")
def inject_anomaly(payload: dict):
    node_id = payload.get("node_id", "NODE-01")
    anomaly_type = payload.get("anomaly_type")
    
    if node_id in IOT_NODES:
        IOT_NODES[node_id]["anomaly_mode"] = anomaly_type
        if anomaly_type is None:
            IOT_NODES[node_id]["telemetry"]["ph"] = 7.35
            IOT_NODES[node_id]["telemetry"]["Turbidity"] = 1.4
            IOT_NODES[node_id]["telemetry"]["Trihalomethanes"] = 55.0
            IOT_NODES[node_id]["telemetry"]["Chloramines"] = 4.5
        return {"status": "SUCCESS", "node_id": node_id, "anomaly_mode": anomaly_type}
    return JSONResponse(status_code=400, content={"error": "Invalid Node ID"})

@app.post("/api/actuators/control")
def control_actuator(payload: dict):
    node_id = payload.get("node_id", "NODE-01")
    actuator_key = payload.get("actuator")
    new_state = payload.get("state")
    
    if node_id in IOT_NODES and actuator_key in IOT_NODES[node_id]["actuators"]:
        IOT_NODES[node_id]["actuators"][actuator_key] = new_state
        return {"status": "SUCCESS", "node_id": node_id, "actuator": actuator_key, "new_state": new_state}
    return JSONResponse(status_code=400, content={"error": "Actuator or node not found"})

@app.get("/api/forecast")
def get_wqi_forecast(node_id: str = "NODE-01"):
    node = IOT_NODES.get(node_id, IOT_NODES["NODE-01"])
    current_wqi = ml_engine.calculate_wqi(
        ph=node["telemetry"]["ph"],
        turbidity=node["telemetry"]["Turbidity"],
        tds=node["telemetry"]["Solids"],
        do=node["telemetry"]["DO"],
        conductivity=node["telemetry"]["Conductivity"],
        chloramines=node["telemetry"]["Chloramines"]
    )
    hist = [current_wqi + random.uniform(-1.5, 1.5) for _ in range(10)]
    forecast_data = ml_engine.forecast_wqi_trend(hist, hours_ahead=24)
    return forecast_data

@app.get("/api/db-stats")
def get_database_status():
    """Returns total rows & stats from SQLite aquasense.db database."""
    return {
        "status": "ONLINE",
        "database_engine": "SQLite 3",
        "database_file": "aquasense.db",
        "tables": database.get_db_stats()
    }

@app.get("/api/dataset")
def get_dataset(page: int = 1, limit: int = 25):
    ds = ml_engine.dataset
    if PANDAS_AVAILABLE and isinstance(ds, pd.DataFrame):
        total_records = len(ds)
        start_idx = (page - 1) * limit
        end_idx = min(start_idx + limit, total_records)
        records = ds.iloc[start_idx:end_idx].to_dict(orient="records")
    else:
        total_records = len(ds)
        start_idx = (page - 1) * limit
        end_idx = min(start_idx + limit, total_records)
        records = ds[start_idx:end_idx]

    return {
        "page": page,
        "limit": limit,
        "total_records": total_records,
        "total_pages": (total_records + limit - 1) // limit,
        "records": records,
        "metrics": ml_engine.metrics,
        "feature_importances": ml_engine.feature_importances
    }

@app.post("/api/train")
def train_model():
    new_metrics = ml_engine.initialize_dataset_and_train()
    return {
        "status": "SUCCESS",
        "message": "AI Models Retrained Successfully on 2,500 Industrial Water Samples!",
        "metrics": new_metrics,
        "feature_importances": ml_engine.feature_importances
    }

@app.post("/api/dataset/upload")
async def upload_custom_dataset(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        if PANDAS_AVAILABLE:
            df = pd.read_csv(io.BytesIO(contents))
            new_metrics = ml_engine.initialize_dataset_and_train(custom_df=df)
            return {
                "status": "SUCCESS",
                "message": f"Successfully loaded CSV with {len(df)} rows and retrained ML models!",
                "metrics": new_metrics
            }
        else:
            return JSONResponse(status_code=400, content={"error": "Pandas missing"})
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/api/reports/pdf")
def download_pdf_report(node_id: str = "NODE-01"):
    node = IOT_NODES.get(node_id, IOT_NODES["NODE-01"])
    ai_res = ml_engine.predict_sample(node["telemetry"])
    hist = [ai_res["wqi"]] * 10
    forecast_data = ml_engine.forecast_wqi_trend(hist)

    pdf_bytes = generate_water_report_pdf(node_id, node["telemetry"], ai_res, forecast_data)
    
    filename = f"AquaSense_Report_{node_id}_{int(time.time())}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())
