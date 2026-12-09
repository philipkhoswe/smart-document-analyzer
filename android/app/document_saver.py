"""Native Android save-document flow using the Storage Access Framework."""

from kivy.clock import Clock


REQUEST_CODE = 4818
REPORT_FILENAME = "smart-document-analysis-report.txt"


class AndroidDocumentSaver:
    """Save a UTF-8 text report through Android's document picker."""

    def __init__(self, on_saved, on_error):
        self.on_saved = on_saved
        self.on_error = on_error
        self._activity_api = None
        self._pending_report = None
        self._callback_bound = False
        self._writing = False

    def save(self, report):
        if not isinstance(report, str) or not report:
            self._report_error("There is no report available to save.")
            return

        if self._activity_api is not None:
            self.close()

        try:
            from android import activity
            from jnius import autoclass, cast

            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Activity = autoclass("android.app.Activity")

            self._activity_api = {
                "activity_module": activity,
                "activity": cast(
                    "android.app.Activity",
                    PythonActivity.mActivity,
                ),
                "result_ok": Activity.RESULT_OK,
            }
            self._pending_report = report

            activity.bind(on_activity_result=self._on_activity_result)
            self._callback_bound = True

            intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("text/plain")
            intent.putExtra(Intent.EXTRA_TITLE, REPORT_FILENAME)

            self._activity_api["activity"].startActivityForResult(
                intent, REQUEST_CODE
            )

        except Exception as exc:
            self.close()
            self._report_error(
                "Could not open the save dialog: {}".format(exc)
            )

    def _on_activity_result(self, request_code, result_code, intent):
        if request_code != REQUEST_CODE:
            return

        if self._activity_api is None or self._writing:
            return

        if result_code != self._activity_api["result_ok"] or intent is None:
            self.close()
            return

        self._writing = True
        Clock.schedule_once(
            lambda _dt: self._write_report(intent), 0
        )

    def _write_report(self, intent):
        stream = None
        writer = None
        error_message = None
        saved = False

        try:
            from jnius import autoclass

            uri = intent.getData()
            if uri is None:
                raise ValueError("Android did not provide a save location.")

            activity = self._activity_api["activity"]
            resolver = activity.getContentResolver()
            stream = resolver.openOutputStream(uri)

            if stream is None:
                raise OSError("Android could not open the selected location.")

            OutputStreamWriter = autoclass("java.io.OutputStreamWriter")
            writer = OutputStreamWriter(stream, "UTF-8")
            writer.write(self._pending_report)
            writer.flush()

            # A successful close is part of a successful save.
            writer.close()
            writer = None
            stream = None
            saved = True

        except Exception as exc:
            error_message = "Could not save the report: {}".format(exc)

        finally:
            if writer is not None:
                try:
                    writer.close()
                except Exception:
                    pass
            elif stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass

            self.close()

        if saved:
            self.on_saved()
        elif error_message is not None:
            self._report_error(error_message)

    def close(self):
        if self._activity_api is not None and self._callback_bound:
            try:
                self._activity_api["activity_module"].unbind(
                    on_activity_result=self._on_activity_result
                )
            except Exception:
                pass

        self._callback_bound = False
        self._activity_api = None
        self._pending_report = None
        self._writing = False

    def _report_error(self, message):
        Clock.schedule_once(
            lambda _dt: self.on_error(message), 0
        )
