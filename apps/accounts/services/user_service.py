from django.contrib.auth import get_user_model

User = get_user_model()


class UserService:

    @staticmethod
    def get_customers():
        return User.objects.filter(
            role=User.Role.CUSTOMER
        )

    @staticmethod
    def get_agents():
        return User.objects.filter(
            role=User.Role.AGENT
        )

    @staticmethod
    def get_supervisors():
        return User.objects.filter(
            role=User.Role.SUPERVISOR
        )

    @staticmethod
    def get_active_users():
        return User.objects.filter(
            is_active=True
        )