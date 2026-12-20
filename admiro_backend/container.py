# -*- coding: utf-8 -*-
"""
Dependency Injection Container (Service Locator / IoC).
Adheres strictly to Dependency Inversion Principle (DIP).
Wires concrete implementations to abstractions in a single composable location.
"""

from typing import Optional
from admiro_backend.config.settings import settings
from db import db_manager as unified_db_manager
from admiro_backend.services.auth.hasher import Pbkdf2PasswordHasher
from admiro_backend.services.auth.token_service import JwtTokenProvider
from admiro_backend.services.auth.auth_service import AuthService
from admiro_backend.services.database.user_repository import UserRepository
from admiro_backend.services.database.profile_repository import ProfileRepository
from admiro_backend.services.database.chat_repository import ChatRepository
from admiro_backend.services.onboarding.stream_engine import StreamRecommendationEngine
from admiro_backend.services.onboarding.aptitude_service import AptitudeService
from admiro_backend.services.onboarding.onboarding_service import OnboardingService
from admiro_backend.services.cutoff.search_service import CutoffService
from admiro_backend.services.cutoff.resolver_service import CollegeResolverService
from admiro_backend.services.chat.context_builder import StudentContextBuilder
from admiro_backend.services.chat.chat_service import ChatService
from admiro_backend.services.notifications.email_service import EmailService
from admiro_backend.services.subscription.subscription_service import SubscriptionService
from admiro_backend.services.career.career_service import CareerService
from admiro_backend.services.documents.pdf_service import DocumentService

class Container:
    """Centralized Dependency Injection Container for Admiro Platform."""

    def __init__(self, db_manager=None):
        # 1. Infrastructure & Persistence
        self.db_manager = db_manager or unified_db_manager
        self.user_repo = UserRepository(self.db_manager)
        self.profile_repo = ProfileRepository(self.db_manager)
        self.chat_repo = ChatRepository(self.db_manager)

        # 2. Security, Tokens & Notifications
        self.hasher = Pbkdf2PasswordHasher()
        self.token_provider = JwtTokenProvider()
        self.email_service = EmailService()

        # 3. Domain Services
        self.auth_service = AuthService(
            user_repo=self.user_repo,
            hasher=self.hasher,
            token_provider=self.token_provider,
            email_service=self.email_service,
        )

        self.stream_engine = StreamRecommendationEngine()
        self.aptitude_service = AptitudeService()
        self.onboarding_service = OnboardingService(
            profile_repo=self.profile_repo,
            stream_engine=self.stream_engine
        )

        self.subscription_service = SubscriptionService(self.db_manager)
        self.document_service = DocumentService(self.db_manager)

        self.cutoff_service = CutoffService()
        self.resolver_service = CollegeResolverService()

        self.context_builder = StudentContextBuilder()
        self.chat_service = ChatService(
            chat_repo=self.chat_repo,
            profile_repo=self.profile_repo,
            user_repo=self.user_repo,
            token_provider=self.token_provider,
            context_builder=self.context_builder,
            document_service=self.document_service,
        )
        self.career_service = CareerService(self.db_manager)

        from admiro_backend.services.admission.admission_service import AdmissionService
        from admiro_backend.services.alerts.push_service import PushService
        from admiro_backend.services.growth.counsellor_service import CounsellorService
        from admiro_backend.services.growth.family_service import FamilyService
        from admiro_backend.services.growth.referral_service import ReferralService
        from admiro_backend.services.growth.whatsapp_service import WhatsAppService
        from admiro_backend.services.journey.journey_service import JourneyService

        self.admission_service = AdmissionService(self.db_manager, self.cutoff_service, self.profile_repo,
                                                  self.user_repo, self.context_builder)
        self.push_service = PushService(self.db_manager)
        self.journey_service_factory = lambda: JourneyService(self.db_manager, push=self.push_service)
        self.family_service = FamilyService(self.db_manager)
        self.referral_service = ReferralService(self.db_manager, self.subscription_service)
        self.counsellor_service = CounsellorService(self.db_manager, self.journey_service_factory)
        self.whatsapp_service = WhatsAppService(self.db_manager, self.chat_service, self.subscription_service)
        self.chat_service.attach_tools(self.admission_service, self.subscription_service)

        # Super admin panel
        from admiro_backend.services.admin.admin_auth import AdminAuthService
        from admiro_backend.services.admin.app_config import AppConfigService
        from admiro_backend.services.admin.user_admin import UserAdminService
        self.app_config = AppConfigService(self.db_manager)
        self.admin_auth = AdminAuthService(self.db_manager, self.hasher, self.token_provider)
        self.user_admin = UserAdminService(self.db_manager, self.subscription_service)
        from admiro_backend.services.admin.insights import InsightsService
        self.insights = InsightsService(self.db_manager, self.chat_service)

# Global default container instance
container = Container()
