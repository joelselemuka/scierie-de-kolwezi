from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        from django import forms
        _orig = forms.Field.__init__

        def _patched(self, *args, **kwargs):
            _orig(self, *args, **kwargs)
            w = self.widget
            existing = w.attrs.get("class", "")
            if isinstance(w, forms.CheckboxInput):
                pass
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = (existing + " form-control form-select").strip()
            elif isinstance(w, forms.Textarea):
                w.attrs["class"] = (existing + " form-control").strip()
            else:
                w.attrs["class"] = (existing + " form-control").strip()

        forms.Field.__init__ = _patched
