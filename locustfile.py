from locust import HttpUser, task, between
import random

class OLNUser(HttpUser):
    wait_time = between(1, 4)   # Realistic pause between actions

    @task(5)   # Highest priority - most users do this
    def home_page(self):
        self.client.get("/")

    @task(4)
    def poems_page(self):
        self.client.get("/response-to-windrush/")   # Keep your specific page

    @task(3)
    def all_poems_or_list(self):
        self.client.get("/poems/")   # Add other main pages

    @task(2)
    def workbooks_page(self):
        self.client.get("/workbooks/")

    @task(2)
    def audio_page(self):
        self.client.get("/audios/")

    @task(1)
    def email_signup(self):
        """Test form submission"""
        email = f"loadtest{random.randint(1000, 999999)}@example.com"  # nosec B311
        self.client.post("/signup/", {"email": email}, timeout=10)  # Adjust URL if needed

    @task(1)
    def view_random_product(self):
        self.client.get("/products/")   # or a specific product page