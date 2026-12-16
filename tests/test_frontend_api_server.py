# -*- coding: utf-8 -*-
"""
Tests for AI-CON API Server, Authentication, Onboarding, Stream Engine, and Chat API.
Executes directly against application handlers for 100% deterministic, offline execution.
"""

import sys
import unittest
import json
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
AGENTS_DIR = SCRIPTS_DIR / "agents"

for p in (str(ROOT), str(SCRIPTS_DIR), str(AGENTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from scripts.api_server import (
    health,
    register,
    login,
    get_current_user,
    save_onboarding,
    get_profile,
    calculate_stream_recommendation,
    chat,
    search_colleges,
    RegisterRequest,
    LoginRequest,
    OnboardingSaveRequest,
    StreamRecommendRequest,
    ChatRequest,
    hash_password,
    FRONTEND_DIR
)


class TestFrontendAPIServer(unittest.TestCase):

    def test_health_endpoint(self):
        data = health()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "AI-CON College Consultant")
        self.assertIn("cutoffs_indexed_institutes", data)
        self.assertIn("vector_profiles_indexed", data)

    def test_auth_registration_and_login_lifecycle(self):
        unique_email = f"student_test_{int(time.time() * 1000)}@example.com"
        reg_req = RegisterRequest(
            name="Pooja Patil",
            email=unique_email,
            password="SecurePassword123"
        )
        res_reg = register(reg_req)
        self.assertTrue(res_reg["success"])
        self.assertIn("token", res_reg)
        self.assertEqual(res_reg["user"]["name"], "Pooja Patil")
        self.assertEqual(res_reg["user"]["email"], unique_email)

        # Test duplicate registration rejection
        with self.assertRaises(Exception):
            register(reg_req)

        # Test valid login
        login_req = LoginRequest(email=unique_email, password="SecurePassword123")
        res_login = login(login_req)
        self.assertTrue(res_login["success"])
        self.assertEqual(res_login["user"]["email"], unique_email)

        # Test invalid password rejection
        bad_req = LoginRequest(email=unique_email, password="WrongPassword")
        with self.assertRaises(Exception):
            login(bad_req)

        # Test get_current_user with token
        user_info = get_current_user(token=res_login["token"])
        self.assertTrue(user_info["is_authenticated"])
        self.assertEqual(user_info["user"]["name"], "Pooja Patil")

    def test_onboarding_persistence_lifecycle(self):
        # Profiles are tenant data: saving/reading requires the owner's token.
        reg = register(RegisterRequest(name="Siddharth Deshmukh",
                                       email=f"onboard_{int(time.time() * 1000)}@example.com",
                                       password="SecurePassword123"))
        test_uid, test_token = reg["user"]["id"], reg["token"]
        save_req = OnboardingSaveRequest(
            user_id=test_uid,
            current_step=4,
            personal_info={
                "fullName": "Siddharth Deshmukh",
                "district": "Pune",
                "state": "Maharashtra"
            },
            academic_info={
                "level": "Class 10 (Secondary School)",
                "board": "Maharashtra State Board",
                "school": "Ferguson High School"
            },
            marks_info={
                "maths": 92,
                "science": 90,
                "english": 85,
                "social_science": 80,
                "percentage": 86.8
            },
            interests_info={
                "tags": ["technology", "engineering", "maths_puzzles"],
                "ambitions": "Pursue Computer Engineering at COEP Pune"
            },
            selected_stream="science_pcm",
            is_confirmed=False
        )
        save_res = save_onboarding(save_req, token=test_token)
        self.assertTrue(save_res["success"])

        # Unauthenticated callers can neither write nor read this tenant's profile
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as cm:
            save_onboarding(save_req)
        self.assertEqual(cm.exception.status_code, 401)
        with self.assertRaises(HTTPException) as cm:
            get_profile(test_uid)
        self.assertEqual(cm.exception.status_code, 401)

        # Fetch profile and verify fields
        prof = get_profile(test_uid, token=test_token)
        self.assertEqual(prof["user_id"], test_uid)
        self.assertEqual(prof["current_step"], 4)
        self.assertEqual(prof["personal_info"]["fullName"], "Siddharth Deshmukh")
        self.assertEqual(prof["marks_info"]["maths"], 92)
        self.assertEqual(prof["selected_stream"], "science_pcm")
        self.assertFalse(prof["is_confirmed"])

        # Update profile to confirmed
        confirm_req = OnboardingSaveRequest(user_id=test_uid, current_step=7, is_confirmed=True)
        save_onboarding(confirm_req, token=test_token)
        prof_updated = get_profile(test_uid, token=test_token)
        self.assertTrue(prof_updated["is_confirmed"])
        self.assertEqual(prof_updated["current_step"], 7)

    def test_stream_recommendation_engine(self):
        # Scenario: Student with high Maths & Science + Technical interests
        req_pcm = StreamRecommendRequest(
            marks={
                "maths": 95,
                "science": 92,
                "english": 80,
                "social_science": 75,
                "overall_percentage": 88.5
            },
            interests={
                "tags": ["technology", "engineering", "maths_puzzles"],
                "text": "I want to build software and study Computer Engineering."
            },
            aptitude_scores={
                "category_percentages": {
                    "logical": 100,
                    "numerical": 100,
                    "scientific": 85,
                    "business": 60,
                    "creative": 70,
                    "communication": 75,
                    "analytical": 90
                }
            }
        )
        rec = calculate_stream_recommendation(req_pcm)
        self.assertTrue(rec["success"])
        self.assertEqual(rec["recommended_stream"]["id"], "science_pcm")
        self.assertGreaterEqual(rec["recommended_stream"]["score"], 88.0)
        self.assertIn("alternatives", rec)
        self.assertGreaterEqual(len(rec["all_streams"]), 4)

        # Verify key subjects & career pathways are provided
        self.assertIn("Physics", rec["recommended_stream"]["key_subjects"])
        self.assertTrue(len(rec["recommended_stream"]["career_pathways"]) > 0)
        self.assertTrue(len(rec["recommended_stream"]["reasons"]) > 0)

    def test_chat_rag_query_handling(self):
        # Test chat query dispatch
        chat_req = ChatRequest(
            query="What is the affiliation and autonomy of Government College of Engineering, Amravati?",
            user_id="test_student_chat"
        )
        res = chat(chat_req)
        self.assertTrue(res["success"])
        self.assertIn(res["status"], ("answered", "evidence_only", "needs_clarification", "fallback"))
        self.assertTrue(len(res["message"]) > 0)

    def test_colleges_search_endpoint(self):
        # Test cutoff search mode
        search_res = search_colleges(branch="Computer", min_percentile=90.0, max_percentile=95.0, limit=5)
        self.assertIn("results", search_res)
        self.assertIn("total", search_res)
        self.assertIn(search_res["mode"], ("cutoffs", "directory", "empty"))

    @unittest.skipUnless((FRONTEND_DIR / "index.html").is_file(), "admiro-web not built (npm run build)")
    def test_frontend_assets_integrity(self):
        # admiro-web is a Vite SPA: index.html + content-hashed JS/CSS bundles under assets/
        index_text = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('<div id="root">', index_text)
        self.assertIn("Admiro", index_text)
        assets = list((FRONTEND_DIR / "assets").glob("index-*.js"))
        styles = list((FRONTEND_DIR / "assets").glob("index-*.css"))
        self.assertTrue(assets, "hashed JS bundle must exist")
        self.assertTrue(styles, "hashed CSS bundle must exist")
        self.assertGreater(assets[0].stat().st_size, 10_000)

    def test_jwt_cryptographic_verification(self):
        from scripts.auth import decode_access_token, JWT_SECRET
        import jwt

        unique_email = f"jwt_student_{int(time.time() * 1000)}@example.com"
        reg_res = register(RegisterRequest(name="Kavita Joshi", email=unique_email, password="SecurePassword123"))
        token = reg_res["token"]

        # 1. Decode token and verify claims
        claims = decode_access_token(token)
        self.assertEqual(claims["email"], unique_email)
        self.assertEqual(claims["name"], "Kavita Joshi")
        self.assertIn("exp", claims)
        self.assertIn("iat", claims)

        # 2. Tampered token must fail
        tampered = token[:-4] + "abcd"
        with self.assertRaises(Exception):
            decode_access_token(tampered)

        # 3. get_current_user with valid token
        auth_me = get_current_user(token=token)
        self.assertTrue(auth_me["is_authenticated"])
        self.assertEqual(auth_me["user"]["email"], unique_email)

    def test_multi_tenant_user_isolation(self):
        # Verify complete data isolation between User 1 and User 2 (like ChatGPT / Claude)
        t = int(time.time() * 1000)
        u1_res = register(RegisterRequest(name="User One", email=f"u1_{t}@test.com", password="Password123"))
        u2_res = register(RegisterRequest(name="User Two", email=f"u2_{t}@test.com", password="Password123"))

        u1_id, u1_token = u1_res["user"]["id"], u1_res["token"]
        u2_id, u2_token = u2_res["user"]["id"], u2_res["token"]

        # Save User 1 profile
        save_onboarding(OnboardingSaveRequest(
            user_id=u1_id,
            personal_info={"fullName": "User One", "district": "Mumbai", "category": "OPEN"},
            marks_info={"overall_percentage": 92.0}
        ), token=u1_token)

        # Save User 2 profile
        save_onboarding(OnboardingSaveRequest(
            user_id=u2_id,
            personal_info={"fullName": "User Two", "district": "Nagpur", "category": "SC"},
            marks_info={"overall_percentage": 82.0}
        ), token=u2_token)

        # User 1 reads their own profile
        p1 = get_profile(u1_id, token=u1_token)
        self.assertEqual(p1["personal_info"]["fullName"], "User One")
        self.assertEqual(p1["personal_info"]["district"], "Mumbai")

        # User 2 reads their own profile
        p2 = get_profile(u2_id, token=u2_token)
        self.assertEqual(p2["personal_info"]["fullName"], "User Two")
        self.assertEqual(p2["personal_info"]["district"], "Nagpur")

        # User 1 attempts to access User 2's profile with User 1's token -> Must be rejected with 403 Forbidden!
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as cm:
            get_profile(u2_id, token=u1_token)
        self.assertEqual(cm.exception.status_code, 403)

        # Chat isolation: User 1 sends message
        chat(ChatRequest(query="My private question from User One", user_id=u1_id, token=u1_token))

        # User 2 checks chat history -> User 1's message must NOT exist in User 2's history!
        from scripts.api_server import get_chat_history
        u2_history = get_chat_history(u2_id, token=u2_token)
        for msg in u2_history["history"]:
            self.assertNotIn("User One", msg["content"])

    def test_personalized_chatbot_context(self):
        # Test that chatbot actively incorporates authenticated student onboarding facts
        t = int(time.time() * 1000)
        reg = register(RegisterRequest(name="Ananya Kulkarni", email=f"ananya_{t}@test.com", password="Password123"))
        uid = reg["user"]["id"]
        token = reg["token"]

        # Onboard student with OBC category, Pune district, 88.0% marks
        save_onboarding(OnboardingSaveRequest(
            user_id=uid,
            personal_info={"fullName": "Ananya Kulkarni", "district": "Pune", "category": "OBC"},
            marks_info={"overall_percentage": 88.0, "maths": 94, "science": 92},
            interests_info={"tags": ["technology", "engineering"], "ambitions": "COEP Pune"},
            selected_stream="science_pcm"
        ), token=token)

        # Query chatbot
        chat_res = chat(ChatRequest(
            query="Which engineering colleges can I get in Pune?",
            user_id=uid,
            token=token
        ))
        self.assertTrue(chat_res["success"])
        self.assertTrue(chat_res.get("student_context_applied"))
        self.assertEqual(chat_res.get("personalized_for"), "Ananya Kulkarni")
        self.assertIn("Personalized", chat_res["message"])
        self.assertTrue("OBC" in chat_res["message"] or "GOBCS" in chat_res["message"] or "Ananya" in chat_res["message"])


if __name__ == "__main__":
    unittest.main()
