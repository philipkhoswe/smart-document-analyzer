"""Smart Document Analyzer - standalone Android application."""

import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.utils import get_color_from_hex

from .document_picker import AndroidDocumentPicker
from .document_saver import AndroidDocumentSaver
from .document_service import process_document
from .report_service import format_report


NAVY = "#142B49"
TEAL = "#159B91"
WHITE = "#FFFFFF"
BACKGROUND = "#F3F6FA"
TEXT = "#24364B"
MUTED = "#78879A"
BORDER = "#E5EAF0"
ERROR = "#B42318"
SUCCESS = "#16794B"


def color(value):
    return get_color_from_hex(value)


class Surface(BoxLayout):
    def __init__(self, fill=WHITE, radius=16, **kwargs):
        super().__init__(**kwargs)
        self.radius = dp(radius)

        with self.canvas.before:
            self.bg_color = Color(*color(fill))
            self.bg_shape = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[self.radius],
            )

        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.bg_shape.pos = self.pos
        self.bg_shape.size = self.size


def make_label(
    value="",
    size=14,
    shade=TEXT,
    bold=False,
    height=None,
    halign="left",
):
    label = Label(
        text=value,
        color=color(shade),
        font_size=sp(size),
        bold=bold,
        halign=halign,
        valign="middle",
        size_hint_y=None if height is not None else 1,
        height=dp(height) if height is not None else 0,
    )
    label.bind(
        size=lambda instance, dimensions: setattr(
            instance, "text_size", (dimensions[0], None)
        )
    )
    return label


def make_button(value, fill=TEAL, height=48):
    button = Button(
        text=value,
        size_hint_y=None,
        height=dp(height),
        background_normal="",
        background_down="",
        background_color=color(fill),
        color=color(WHITE),
        bold=True,
        font_size=sp(14),
    )
    return button


class Dashboard(App):
    def build(self):
        self.title = "Smart Document Analyzer"
        Window.clearcolor = color(BACKGROUND)

        self.last_analysis = None
        self.last_source_name = None
        self.busy = False

        self.picker = AndroidDocumentPicker(
            self._on_document_selected,
            self._show_error,
        )
        self.saver = AndroidDocumentSaver(
            self._on_report_saved,
            self._show_error,
        )

        root = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(18), dp(18), dp(18), dp(16)],
            spacing=dp(13),
        )
        root.bind(minimum_height=root.setter("height"))

        header = Surface(
            fill=NAVY,
            radius=18,
            orientation="horizontal",
            size_hint_y=None,
            height=dp(72),
            padding=[dp(16), dp(10)],
            spacing=dp(12),
        )
        brand_mark = Surface(
            fill=TEAL,
            radius=11,
            size_hint=(None, None),
            size=(dp(43), dp(43)),
        )
        brand_mark.add_widget(make_label(
            "S", 24, WHITE, True, halign="center"
        ))

        brand_text = BoxLayout(
            orientation="vertical",
            spacing=dp(1),
        )
        brand_text.add_widget(make_label(
            "SMART DOCUMENT", 13, WHITE, True
        ))
        brand_text.add_widget(make_label(
            "ANALYZER", 11, "#B9CBDD", True
        ))

        header.add_widget(brand_mark)
        header.add_widget(brand_text)
        root.add_widget(header)

        intro = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(102),
            spacing=dp(6),
        )
        intro.add_widget(make_label(
            "Document insights,\nmade clearer.",
            25, NAVY, True, height=dp(62),
        ))
        intro.add_widget(make_label(
            "Extract useful information from your documents.",
            12, MUTED, height=dp(28),
        ))
        root.add_widget(intro)

        import_card = Surface(
            fill=WHITE,
            radius=17,
            orientation="vertical",
            size_hint_y=None,
            height=dp(230),
            padding=dp(15),
            spacing=dp(7),
        )
        import_card.add_widget(make_label(
            "DOCUMENT WORKSPACE", 10, TEAL, True, height=dp(18)
        ))
        import_card.add_widget(make_label(
            "Start with a document", 18, NAVY, True, height=dp(28)
        ))
        import_card.add_widget(make_label(
            "Choose a TXT, PDF or DOCX file to analyse.",
            12, MUTED, height=dp(22),
        ))

        self.file_label = make_label(
            "No document selected", 11, TEXT, height=dp(23)
        )
        import_card.add_widget(self.file_label)

        self.import_button = make_button("CHOOSE DOCUMENT")
        self.import_button.bind(on_release=self._choose_document)
        import_card.add_widget(self.import_button)

        import_card.add_widget(make_label(
            "Offline analysis • Private on-device processing",
            10, MUTED, height=dp(17),
        ))
        root.add_widget(import_card)

        self.status_label = make_label(
            "Choose a document to begin.", 11, MUTED,
            height=dp(30),
        )
        root.add_widget(self.status_label)

        root.add_widget(make_label(
            "INSIGHTS OVERVIEW", 11, MUTED, True, height=dp(20)
        ))

        stats = BoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(91),
        )

        self.stat_labels = {}
        for key, heading in (
            ("word_count", "WORDS"),
            ("unique_words", "UNIQUE"),
            ("character_count", "CHARACTERS"),
        ):
            card = Surface(
                fill=WHITE,
                radius=14,
                orientation="vertical",
                padding=[dp(9), dp(8)],
                spacing=dp(4),
            )
            card.add_widget(make_label(
                heading, 8, MUTED, True, height=dp(17)
            ))
            value = make_label(
                "—", 22, NAVY, True
            )
            card.add_widget(value)
            self.stat_labels[key] = value
            stats.add_widget(card)

        root.add_widget(stats)

        root.add_widget(make_label(
            "ANALYSIS RESULTS", 11, MUTED, True, height=dp(20)
        ))

        self.keyword_panel = self._make_result_panel(
            "Key keywords",
            "Important terms ranked by frequency",
        )
        root.add_widget(self.keyword_panel)

        self.phrase_panel = self._make_result_panel(
            "Key phrases",
            "Repeated two- and three-word expressions",
        )
        root.add_widget(self.phrase_panel)

        self.export_button = make_button(
            "EXPORT ANALYSIS REPORT", NAVY
        )
        self.export_button.disabled = True
        self.export_button.opacity = 0.45
        self.export_button.bind(on_release=self._export_report)
        root.add_widget(self.export_button)

        root.add_widget(make_label(
            "SMART DOCUMENT ANALYZER  •  VERSION 1.4.0",
            9, MUTED, height=dp(20), halign="center",
        ))

        scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(3),
            scroll_type=["bars", "content"],
        )
        scroll.add_widget(root)
        return scroll

    def _make_result_panel(self, heading, description):
        panel = Surface(
            fill=WHITE,
            radius=14,
            orientation="vertical",
            size_hint_y=None,
            height=dp(115),
            padding=[dp(14), dp(10)],
            spacing=dp(5),
        )
        panel.add_widget(make_label(
            heading, 15, NAVY, True, height=dp(23)
        ))
        panel.add_widget(make_label(
            description, 10, MUTED, height=dp(18)
        ))

        content = make_label(
            "No results yet.", 11, TEXT
        )
        panel.add_widget(content)
        panel.content_label = content
        return panel

    def _choose_document(self, *_):
        if self.busy:
            return

        self._reset_results()
        self.status_label.text = "Opening document picker..."
        self.status_label.color = color(MUTED)
        self.picker.open()

    def _on_document_selected(self, filename, raw_data):
        self.file_label.text = filename
        self._set_busy(True)
        self.status_label.text = "Analysing document..."
        self.status_label.color = color(MUTED)

        worker = threading.Thread(
            target=self._analyse_worker,
            args=(filename, raw_data),
            daemon=True,
        )
        worker.start()

    def _analyse_worker(self, filename, raw_data):
        try:
            result = process_document(filename, raw_data)
            Clock.schedule_once(
                lambda _dt: self._display_results(result), 0
            )
        except Exception as exc:
            message = str(exc) or "The document could not be analysed."
            Clock.schedule_once(
                lambda _dt: self._show_error(message), 0
            )

    def _display_results(self, result):
        self.last_analysis = result
        self.last_source_name = result["filename"]

        for key in (
            "word_count",
            "unique_words",
            "character_count",
        ):
            self.stat_labels[key].text = str(result[key])

        self.keyword_panel.content_label.text = self._format_terms(
            result["keywords"], "word"
        )
        self.phrase_panel.content_label.text = self._format_terms(
            result["key_phrases"], "phrase"
        )

        self.keyword_panel.height = dp(
            76 + min(len(result["keywords"]), 10) * 24
        )
        self.phrase_panel.height = dp(
            76 + min(len(result["key_phrases"]), 10) * 24
        )

        self.export_button.disabled = False
        self.export_button.opacity = 1
        self.status_label.text = "Analysis complete."
        self.status_label.color = color(SUCCESS)
        self._set_busy(False)

    def _format_terms(self, items, field):
        if not items:
            return "No terms identified."

        return "\n".join(
            "{}  •  {} occurrence{}".format(
                item[field],
                item["frequency"],
                "" if item["frequency"] == 1 else "s",
            )
            for item in items
        )

    def _export_report(self, *_):
        if not self.last_analysis:
            self._show_error("Analyse a document before exporting.")
            return

        try:
            report = format_report(
                self.last_analysis,
                self.last_source_name,
            )
            self.saver.save(report)
            self.status_label.text = "Choose where to save the report."
            self.status_label.color = color(MUTED)
        except Exception as exc:
            self._show_error(str(exc))

    def _on_report_saved(self):
        self.status_label.text = "Report saved successfully."
        self.status_label.color = color(SUCCESS)

    def _show_error(self, message):
        self._set_busy(False)
        self.status_label.text = message
        self.status_label.color = color(ERROR)

    def _reset_results(self):
        self.last_analysis = None
        self.last_source_name = None

        for value in self.stat_labels.values():
            value.text = "—"

        self.keyword_panel.content_label.text = "No results yet."
        self.phrase_panel.content_label.text = "No results yet."
        self.keyword_panel.height = dp(115)
        self.phrase_panel.height = dp(115)

        self.export_button.disabled = True
        self.export_button.opacity = 0.45

    def _set_busy(self, busy):
        self.busy = busy
        self.import_button.disabled = busy
        self.import_button.text = (
            "ANALYSING..." if busy else "CHOOSE DOCUMENT"
        )

    def on_stop(self):
        self.picker.close()
        self.saver.close()


if __name__ == "__main__":
    Dashboard().run()
