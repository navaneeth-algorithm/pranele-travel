from pranele_travel.setup.branding import setup_branding


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	setup_branding()
