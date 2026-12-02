from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class UserJWTScheme(SimpleJWTScheme):
    target_class = "apps.accounts.authentication.UserJWTAuthentication"
    name = "jwtAuth"
