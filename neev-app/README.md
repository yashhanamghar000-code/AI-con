# Neev AI Mobile App (Expo)

Separate React Native / Expo mobile interface for Neev AI, connected to the FastAPI backend (`scripts/api_server.py`).

## Quick Start & Testing

1. Start the backend API server from the repository root:
   ```bash
   python scripts/api_server.py --host 0.0.0.0 --port 8000
   ```
2. Start Expo inside `neev-app/`:
   ```bash
   cd neev-app
   npm install
   npx expo start
   ```
3. Scan the QR code with **Expo Go** on Android/iOS, or press `w` to test in browser (`npx expo start --web`).

If testing on a physical phone over Wi-Fi and auto-detection does not resolve your machine IP, open the **Profile** tab inside the app and set **FastAPI Server URL** to `http://<YOUR_PC_LAN_IP>:8000`.
