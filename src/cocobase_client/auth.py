import httpx
from typing import Optional, Dict, Any, Callable


class AppUser(dict):
    """
    Thin wrapper around a dict to represent an authenticated user.
    Mirrors the flexible user object returned by the API.
    """
    pass


class AuthCallbacks:
    """
    Container for authentication lifecycle callbacks.
    These mirror the callbacks provided in the TypeScript SDK.
    """

    def __init__(self):
        self.onLogin: Optional[Callable[[AppUser, str], None]] = None
        self.onRegister: Optional[Callable[[AppUser, str], None]] = None
        self.onLogout: Optional[Callable[[], None]] = None
        self.onUserUpdate: Optional[Callable[[AppUser], None]] = None
        self.onTokenChange: Optional[Callable[[Optional[str]], None]] = None
        self.onAuthStateChange: Optional[Callable[[bool], None]] = None


class AuthHandler:
    """
    Authentication handler for Cocobase.

    This is a synchronous HTTP client designed to behave the same way
    as the TypeScript auth.ts module.
    """

    def __init__(self, base_url: str, api_key: Optional[str] = None):
        # Normalize base URL
        self.base_url = base_url.rstrip("/")

        # Optional API key (sent as x-api-key)
        self.api_key = api_key

        # Auth state
        self.token: Optional[str] = None
        self.user: Optional[AppUser] = None

        # Callback registry
        self.callbacks = AuthCallbacks()

        # Persistent HTTP client (connection pooling)
        self.client = httpx.Client(timeout=10.0)

    def _headers(self) -> Dict[str, str]:
        """
        Build request headers dynamically based on auth state.
        """
        headers = {"Content-Type": "application/json"}

        if self.api_key:
            headers["x-api-key"] = self.api_key

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        return headers

    def onAuthEvent(self, callbacks: AuthCallbacks):
        """
        Register authentication lifecycle callbacks.
        Replaces the existing callback container.
        """
        self.callbacks = callbacks

    def setToken(self, token: Optional[str]):
        """
        Update the auth token and fire token-related callbacks.
        """
        self.token = token

        if self.callbacks.onTokenChange:
            self.callbacks.onTokenChange(token)

        if self.callbacks.onAuthStateChange:
            self.callbacks.onAuthStateChange(token is not None)

    def setUser(self, user: Dict[str, Any]):
        """
        Set the current authenticated user.
        """
        self.user = AppUser(user)

        if self.callbacks.onUserUpdate:
            self.callbacks.onUserUpdate(self.user)

    def isAuthenticated(self) -> bool:
        """
        Check whether the client is currently authenticated.
        """
        return self.token is not None

    def login(self, email: str, password: str):
        """
        Authenticate a user using email and password.
        """
        res = self.client.post(
            f"{self.base_url}/auth-collections/login",
            json={"email": email, "password": password},
            headers=self._headers(),
        )
        res.raise_for_status()

        data = res.json()

        # Update auth state
        self.setToken(data["access_token"])
        self.setUser(data["user"])

        # Fire login callback
        if self.callbacks.onLogin:
            self.callbacks.onLogin(self.user, self.token)

    def register(self, email: str, password: str, data: Optional[dict] = None):
        """
        Register a new user.
        """
        res = self.client.post(
            f"{self.base_url}/auth-collections/signup",
            json={
                "email": email,
                "password": password,
                "data": data,
            },
            headers=self._headers(),
        )
        res.raise_for_status()

        payload = res.json()

        # Update auth state
        self.setToken(payload["access_token"])
        self.setUser(payload["user"])

        # Fire register callback
        if self.callbacks.onRegister:
            self.callbacks.onRegister(self.user, self.token)

    def logout(self):
        """
        Clear authentication state and fire logout callbacks.
        """
        self.token = None
        self.user = None

        if self.callbacks.onLogout:
            self.callbacks.onLogout()

        if self.callbacks.onTokenChange:
            self.callbacks.onTokenChange(None)

        if self.callbacks.onAuthStateChange:
            self.callbacks.onAuthStateChange(False)

    def getCurrentUser(self) -> AppUser:
        """
        Fetch the currently authenticated user from the API.
        """
        if not self.token:
            raise RuntimeError("User is not authenticated")

        res = self.client.get(
            f"{self.base_url}/auth-collections/user",
            headers=self._headers(),
        )
        res.raise_for_status()

        self.setUser(res.json())
        return self.user
