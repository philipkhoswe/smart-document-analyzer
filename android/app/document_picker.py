"""Native Android document picker using the Storage Access Framework."""

from kivy.clock import Clock


REQUEST_CODE = 4817
MAX_FILE_SIZE = 5 * 1024 * 1024


class AndroidDocumentPicker:
    """Open a document and return its display name and bytes to Python."""

    def __init__(self, on_document, on_error):
        self.on_document = on_document
        self.on_error = on_error
        self._activity_api = None
        self._callback_bound = False
        self._loading = False

    def open(self):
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

            activity.bind(on_activity_result=self._on_activity_result)
            self._callback_bound = True

            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")

            self._activity_api["activity"].startActivityForResult(
                intent, REQUEST_CODE
            )

        except Exception as exc:
            self.close()
            self._report_error(
                "Could not open the document picker: {}".format(exc)
            )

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
        self._loading = False

    def _on_activity_result(self, request_code, result_code, intent):
        if request_code != REQUEST_CODE:
            return

        if self._activity_api is None or self._loading:
            return

        if result_code != self._activity_api["result_ok"] or intent is None:
            self.close()
            return

        self._loading = True
        Clock.schedule_once(
            lambda _dt: self._load_selected_document(intent), 0
        )

    def _load_selected_document(self, intent):
        stream = None
        cursor = None

        try:
            from jnius import autoclass

            OpenableColumns = autoclass("android.provider.OpenableColumns")
            uri = intent.getData()

            if uri is None:
                raise ValueError(
                    "The selected document did not provide a valid URI."
                )

            activity = self._activity_api["activity"]
            resolver = activity.getContentResolver()

            cursor = resolver.query(uri, None, None, None, None)
            filename = "document"

            if cursor is not None:
                try:
                    if cursor.moveToFirst():
                        index = cursor.getColumnIndex(
                            OpenableColumns.DISPLAY_NAME
                        )
                        if index >= 0:
                            candidate = cursor.getString(index)
                            if candidate:
                                filename = str(candidate)
                finally:
                    cursor.close()
                    cursor = None

            stream = resolver.openInputStream(uri)

            if stream is None:
                raise ValueError(
                    "Android could not open the selected document."
                )

            buffer = bytearray(8192)
            chunks = []
            total = 0

            while True:
                count = stream.read(buffer)

                if count == -1:
                    break

                if count == 0:
                    continue

                total += count
                if total > MAX_FILE_SIZE:
                    raise ValueError("File exceeds the 5 MB limit.")

                chunks.append(bytes(buffer[:count]))

            self.on_document(filename, b"".join(chunks))

        except Exception as exc:
            self._report_error(str(exc))

        finally:
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass

            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

            self.close()

    def _report_error(self, message):
        Clock.schedule_once(
            lambda _dt: self.on_error(message), 0
        )
