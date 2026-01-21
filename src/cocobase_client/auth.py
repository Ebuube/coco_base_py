import json
import requests
from typing import Optional, Dict, Any, Callable


class AuthHandler:
    """
    Authentication handler for Cocobase Python client.

    Handles:
    - Login / Register
    - OAuth (Google, GitHub)
    - Token & user session
    - User management
    """

    def __init__(self, config: Dict[str, Any]):
        self.base_url: str = config.get("baseURL", "https://api.cocobase.buzz")
        self.api_key: Optional[str] = config.get("apiKey")

        self.token: Optional[str] = None
        self.user: Optional[Dict[str, Any]] = None

        # Callbacks like: onLogin, onLogout, onUserUpdate
        self.callbacks: Dict[str, Callable] = {}

 # --------------------------------------------------
    # CALLBACK SYSTEM
    # --------------------------------------------------

    def on_auth_event(self, callbacks: Dict[str, Callable]):
        """
        Register auth event callbacks.
        """
        self.callbacks.update(callbacks)

    def clear_auth_callbacks(self):
        self.callbacks = {}


         # --------------------------------------------------
    # TOKEN & USER STATE
    # --------------------------------------------------

    def get_token(self) -> Optional[str]:
        return self.token

    def set_token(self, token: str):
        self.token = token
        if "onTokenChange" in self.callbacks:
            self.callbacks["onTokenChange"](token)

    def set_user(self, user: Dict[str, Any]):
        self.user = user

    def get_user(self) -> Optional[Dict[str, Any]]:
        return self.user

    def is_authenticated(self) -> bool:
        return self.token is not None
    

        # --------------------------------------------------
    # CORE REQUEST METHOD (MOST IMPORTANT)
    # --------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        use_data_key: bool = True,
    ):
        """
        Makes an authenticated HTTP request to Cocobase.
        """
        url = f"{self.base_url}{path}"

        headers = {"Content-Type": "application/json"}

        if self.api_key:
            headers["x-api-key"] = self.api_key

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        payload = None
        if body is not None:
            payload = {"data": body} if use_data_key else body

        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            json=payload,
        )

        if not response.ok:
            raise Exception(
                f"Request failed:\n"
                f"Status: {response.status_code}\n"
                f"URL: {url}\n"
                f"Method: {method}\n"
                f"Error: {response.text}"
            )

        return response.json()


# --------------------------------------------------
    # AUTHENTICATION METHODS
    # --------------------------------------------------

    def login(self, email: str, password: str):
        response = self._request(
            "POST",
            "/auth-collections/login",
            {"email": email, "password": password},
            use_data_key=False,
        )

        self.set_token(response["access_token"])

        if "user" in response and response["user"]:
            self.set_user(response["user"])
        else:
            self.get_current_user()

        if "onLogin" in self.callbacks:
            self.callbacks["onLogin"](self.user, self.token)

    def register(self, email: str, password: str, data: Optional[Dict[str, Any]] = None):
        response = self._request(
            "POST",
            "/auth-collections/signup",
            {"email": email, "password": password, "data": data},
            use_data_key=False,
        )

        self.set_token(response["access_token"])

        if "user" in response:
            self.set_user(response["user"])
        else:
            self.get_current_user()

        if "onRegister" in self.callbacks:
            self.callbacks["onRegister"](self.user, self.token)


# --------------------------------------------------
    # OAUTH METHODS
    # --------------------------------------------------

    def login_with_google(self, id_token: str, platform: Optional[str] = None):
        response = self._request(
            "POST",
            "/auth-collections/google-verify",
            {"id_token": id_token, "platform": platform},
            use_data_key=False,
        )

        self.set_token(response["access_token"])
        self.set_user(response["user"])

        if "onLogin" in self.callbacks:
            self.callbacks["onLogin"](self.user, self.token)

        return self.user

    def login_with_github(self, access_token: str, platform: Optional[str] = None):
        response = self._request(
            "POST",
            "/auth-collections/github-verify",
            {"access_token": access_token, "platform": platform},
            use_data_key=False,
        )

        self.set_token(response["access_token"])
        self.set_user(response["user"])

        if "onLogin" in self.callbacks:
            self.callbacks["onLogin"](self.user, self.token)

        return self.user

    # --------------------------------------------------
    # FILE UPLOAD REGISTRATION
    # --------------------------------------------------

    def register_with_files(
        self,
        email: str,
        password: str,
        data: Optional[Dict[str, Any]] = None,
        files: Optional[Dict[str, Any]] = None,
    ):
        url = f"{self.base_url}/auth-collections/signup"

        form_data = {
            "data": json.dumps({"email": email, "password": password, "data": data})
        }

        upload_files = {}
        if files:
            for key, value in files.items():
                upload_files[key] = value

        headers = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key

        response = requests.post(
            url,
            data=form_data,
            files=upload_files,
            headers=headers,
        )

        if not response.ok:
            raise Exception(f"Registration failed: {response.text}")

        result = response.json()

        self.set_token(result["access_token"])
        self.set_user(result["user"])

        if "onRegister" in self.callbacks:
            self.callbacks["onRegister"](self.user, self.token)

        return self.user


 # --------------------------------------------------
    # LOGOUT
    # --------------------------------------------------

    def logout(self):
        self.token = None
        self.user = None

        if "onLogout" in self.callbacks:
            self.callbacks["onLogout"]()

        if "onTokenChange" in self.callbacks:
            self.callbacks["onTokenChange"](None)

    # --------------------------------------------------
    # USER MANAGEMENT
    # --------------------------------------------------

    def get_current_user(self):
        if not self.token:
            raise Exception("User is not authenticated")

        user = self._request("GET", "/auth-collections/user")
        self.set_user(user)
        return user

    def update_user(
        self,
        data: Optional[Dict[str, Any]] = None,
        email: Optional[str] = None,
        password: Optional[str] = None,
    ):
        if not self.token:
            raise Exception("User is not authenticated")

        body = {}
        if data is not None:
            body["data"] = data
        if email is not None:
            body["email"] = email
        if password is not None:
            body["password"] = password

        user = self._request(
            "PATCH",
            "/auth-collections/user",
            body,
            use_data_key=False,
        )

        self.set_user(user)

        if "onUserUpdate" in self.callbacks:
            self.callbacks["onUserUpdate"](user)

        return user

    def has_role(self, role: str) -> bool:
        if not self.user:
            raise Exception("User is not authenticated")
        return role in self.user.get("roles", [])

    def list_users(self, query_string: str = ""):
        path = f"/auth-collections/users{query_string}"
        return self._request("GET", path)

    def get_user_by_id(self, user_id: str):
        return self._request("GET", f"/auth-collections/users/{user_id}")