from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Download and install the free local English-Hindi Argos translation models."

    def handle(self, *args, **options):
        try:
            import argostranslate.package
        except ImportError as exc:
            raise CommandError(
                "Argos Translate is not installed. Run `pip install -r requirements.txt` first."
            ) from exc

        self.stdout.write("Fetching the Argos model index...")
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        installed = argostranslate.package.get_installed_packages()
        installed_pairs = {(package.from_code, package.to_code) for package in installed}

        required_pairs = (("en", "hi"), ("hi", "en"))
        for source, target in required_pairs:
            if (source, target) in installed_pairs:
                self.stdout.write(f"{source} -> {target} model is already installed.")
                continue

            package = next(
                (
                    candidate
                    for candidate in available
                    if candidate.from_code == source and candidate.to_code == target
                ),
                None,
            )
            if package is None:
                raise CommandError(
                    f"No Argos model is currently available for {source} -> {target}."
                )

            self.stdout.write(f"Downloading {source} -> {target} model...")
            try:
                package_path = package.download()
                argostranslate.package.install_from_path(package_path)
            except Exception as exc:
                raise CommandError(
                    f"Could not install the {source} -> {target} model: {exc}"
                ) from exc

        self.stdout.write(self.style.SUCCESS("Local English-Hindi translation models are ready."))
