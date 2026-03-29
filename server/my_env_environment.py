from server.env import EmailTriageEnv
from server.models import EmailAction, EmailObservation, EnvState

_env = EmailTriageEnv()

class MyEnvironment:
    def reset(self, task_id="task_easy"):
        return _env.reset(task_id=task_id)

    def step(self, action):
        return _env.step(action)

    def state(self):
        return _env.state()
