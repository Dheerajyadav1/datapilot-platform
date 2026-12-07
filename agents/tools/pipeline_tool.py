from pathlib import Path
import json
import os
import requests

from agents.tools.base_tool import BaseTool


class PipelineTool(BaseTool):

    name = "pipeline"

    description = "Pipeline Monitoring Tool"

    def execute(self):

        status = {}

        status["dbt"] = self.dbt_status()

        airflow = self.airflow_status()

        status["airflow"] = airflow

        return status

    def dbt_status(self):

        run_results = Path(
            "dbt_project/target/run_results.json"
        )

        if not run_results.exists():

            return {
                "status": "Not Found"
            }

        with open(run_results, encoding="utf-8") as file:

            results = json.load(file)

        success = 0

        failed = 0

        for result in results.get("results", []):

            status = result.get("status")

            if status in ("success", "pass"):

                success += 1

            elif status != "skipped":

                failed += 1

        return {

            "status": "Healthy" if failed == 0 else "Failed",

            "successful_models": success,

            "failed_models": failed,
        }

    def airflow_status(self):

        base_url = os.getenv("AIRFLOW_BASE_URL")
        if base_url:
            candidates = [base_url.rstrip("/")]
        elif os.getenv("POSTGRES_HOST") == "postgres":
            candidates = [
                "http://airflow-webserver:8080",
                "http://localhost:8080",
            ]
        else:
            candidates = [
                "http://localhost:8080",
                "http://airflow-webserver:8080",
            ]

        auth = (
            os.getenv("AIRFLOW_USER", "airflow"),
            os.getenv("AIRFLOW_PASSWORD", "airflow"),
        )

        last_error = None

        for url in candidates:
            try:
                response = requests.get(
                    f"{url}/api/v1/health",
                    auth=auth,
                    timeout=5,
                )

                if response.status_code == 200:
                    return response.json()

                last_error = {
                    "status": "Unavailable",
                    "status_code": response.status_code,
                    "url": url,
                }
            except Exception as exc:
                last_error = {
                    "status": "Offline",
                    "error": str(exc),
                    "url": url,
                }

        return last_error or {"status": "Offline"}