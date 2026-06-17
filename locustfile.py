from locust import HttpUser, task, between

class WebsiteUser(HttpUser):
    # Simulates a user waiting between 1 and 5 seconds between actions
    wait_time = between(1, 5)

    @task
    def load_homepage(self):
        """Simulates a user visiting the main page."""
        self.client.get("/")

    @task
    def view_poems(self):
        """Simulates a user browsing a specific app feature."""
        # Replace '/poems/' with an actual URL path from your project
        self.client.get("/response-to-windrush/")