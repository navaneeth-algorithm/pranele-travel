from pranele_travel.setup.enquiry import setup_enquiry


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	setup_enquiry()
