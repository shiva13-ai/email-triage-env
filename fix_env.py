
import os

# ── Fix 1: Clean up server/app.py (remove duplicate __main__ blocks) ──────────
app_content = '''try:
    from openenv.core.env_server.http_server import create_app
except Exception as e:
    raise ImportError("openenv is required. Run: uv sync") from e

try:
    from ..models import MyAction, MyObservation
    from .my_env_environment import MyEnvironment
except ModuleNotFoundError:
    from models import MyAction, MyObservation
    from server.my_env_environment import MyEnvironment

app = create_app(
    MyEnvironment,
    MyAction,
    MyObservation,
    env_name="my_env",
    max_concurrent_envs=1,
)

def main(host: str = "0.0.0.0", port: int = 8000):
    import uvicorn
    uvicorn.run(app, host=host, port=port)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    main(port=args.port)
'''
with open("server/app.py", "w") as f:
    f.write(app_content)
print("Fixed server/app.py")

# ── Fix 2: Create server/my_env_environment.py ────────────────────────────────
my_env_content = '''from server.env import EmailTriageEnv
from server.models import EmailAction, EmailObservation, EnvState

_env = EmailTriageEnv()

class MyEnvironment:
    def reset(self, task_id="task_easy"):
        return _env.reset(task_id=task_id)

    def step(self, action):
        return _env.step(action)

    def state(self):
        return _env.state()
'''
with open("server/my_env_environment.py", "w") as f:
    f.write(my_env_content)
print("Created server/my_env_environment.py")

# ── Fix 3: Fix root models.py ─────────────────────────────────────────────────
models_content = '''from server.models import EmailAction as MyAction
from server.models import EmailObservation as MyObservation

__all__ = ["MyAction", "MyObservation"]
'''
with open("models.py", "w") as f:
    f.write(models_content)
print("Fixed models.py")

print()
print("All done! Now run:")
print("  openenv validate")
