class SkillManager:

    def __init__(self):
        self.skills = {}

    def register(
        self,
        name,
        description,
        handler,
    ):
        self.skills[name] = {
            "description":
                description,
            "handler":
                handler,
        }

    def list_skills(self):
        return {
            name:
                info["description"]
            for name, info
            in self.skills.items()
        }

    def execute(
        self,
        name,
        *args,
        **kwargs,
    ):
        if name not in self.skills:
            raise KeyError(
                f"Unknown skill: {name}"
            )

        return self.skills[name][
            "handler"
        ](
            *args,
            **kwargs,
        )
