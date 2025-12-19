class CustomerRouter:
    """
    Ensure Customer1 always uses remote PostgreSQL
    """

    def db_for_read(self, model, **hints):
        if model._meta.db_table == "customers_customer":
            return "remote_pg"
        return None

    def db_for_write(self, model, **hints):
        if model._meta.db_table == "customers_customer":
            return "remote_pg"
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if model_name == "customer1":
            return False
        return None
