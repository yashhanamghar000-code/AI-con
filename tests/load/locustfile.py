# -*- coding: utf-8 -*-
"""
Load test for the Neev API (not part of the unit suite).

  pip install locust
  locust -f tests/load/locustfile.py --host http://localhost:8000
  # headless: locust -f tests/load/locustfile.py --host https://staging.neev.example.in \
  #           --users 50 --spawn-rate 5 --run-time 5m --headless --csv load

Run against STAGING with RATE_LIMIT_*_PER_MIN raised (or from an allow-listed IP),
otherwise you are measuring the rate limiter. Targets to watch: p95 of /api/colleges/search
< 300 ms, p95 of /api/chat < 8 s, error rate < 1 %.
"""
import random
import uuid

from locust import HttpUser, between, task

QUERIES = [
    "Suggest Computer Engineering colleges in Pune for 94.5 percentile OPEN",
    "What is the Computer Engineering cutoff for COEP Pune?",
    "Mechanical colleges in Mumbai for 85 percentile OBC",
    "Compare VJTI and SPIT for IT",
]


class GuestStudent(HttpUser):
    wait_time = between(2, 6)

    def on_start(self):
        self.session_id = uuid.uuid4().hex

    @task(5)
    def search(self):
        pct = round(random.uniform(70, 99), 1)
        self.client.get(f"/api/colleges/search?branch=Computer&category=GOPENS&location=Pune&percentile={pct}",
                        name="/api/colleges/search")

    @task(2)
    def chat(self):
        self.client.post("/api/chat", json={"query": random.choice(QUERIES), "session_id": self.session_id},
                         name="/api/chat", timeout=90)

    @task(1)
    def detail(self):
        self.client.get("/api/colleges/06006?category=GOPENS", name="/api/colleges/{code}")


class RegisteredStudent(HttpUser):
    wait_time = between(3, 8)

    def on_start(self):
        email = f"load_{uuid.uuid4().hex[:10]}@example.com"
        r = self.client.post("/api/auth/register",
                             json={"name": "Load Test", "email": email, "password": "LoadTest123"})
        self.headers = {"Authorization": f"Bearer {r.json().get('token', '')}"}
        self.uid = r.json().get("user", {}).get("id", "guest")

    @task(3)
    def chat(self):
        self.client.post("/api/chat", json={"query": random.choice(QUERIES)}, headers=self.headers,
                         name="/api/chat (auth)", timeout=90)

    @task(1)
    def history(self):
        self.client.get(f"/api/chat/history/{self.uid}", headers=self.headers, name="/api/chat/history/{uid}")
