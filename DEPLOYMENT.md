# 🚀 AquaSense AI — Industrial Deployment Guide

This project is ready for **Zero-Configuration Production Deployment** across multiple cloud providers.

---

## 🌍 1. Instant Live Public Deployment (Active Right Now)

Your local instance is already connected to an active public tunnel:
- **Public URL**: `https://d791b8f952bcb9.lhr.life`
- **Local Network URL**: `http://192.168.0.118:8000`

---

## ☁️ 2. Free Permanent Cloud Deployment on Render (Recommended)

1. Push this folder to a GitHub repository:
   ```bash
   git init
   git add .
   git commit -m "Initial commit for AquaSense AI"
   git remote add origin https://github.com/<your-username>/aquasense-ai.git
   git push -u origin main
   ```
2. Go to [Render.com](https://render.com) and click **"New +" -> "Web Service"**.
3. Select your GitHub repository.
4. Render will automatically detect `render.yaml` or set:
   - **Environment**: Python
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. Click **"Deploy Web Service"**. In ~2 minutes, your website is live at `https://aquasense-ai.onrender.com` 24/7!

---

## 🚆 3. Deployment on Railway

1. Install Railway CLI or connect via GitHub on [Railway.app](https://railway.app).
2. Click **"New Project" -> "Deploy from GitHub repo"**.
3. Railway automatically detects `Procfile` and `Dockerfile` and deploys your service with a custom domain.

---

## 🐳 4. Docker Container Deployment

To run containerized anywhere (Docker Desktop, AWS EC2, GCP, Azure):
```bash
docker build -t aquasense-ai .
docker run -d -p 8000:8000 --name aquasense aquasense-ai
```
Access at `http://localhost:8000`.
