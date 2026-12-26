
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner


class CameraSettingsScreen(Screen):

    def __init__(
        self,
        on_back=None,
        on_source_change=None,
        current_source="phone",
        **kwargs
    ):
        super().__init__(**kwargs)

        self.on_back = on_back
        self.on_source_change = on_source_change
        self.current_source = current_source

        layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        title = Label(
            text="CAMERA SETTINGS",
            font_size="26sp",
            bold=True,
            size_hint=(1, 0.15)
        )

        source_label = Label(
            text="SELECT CAMERA SOURCE",
            font_size="18sp",
            size_hint=(1, 0.10)
        )

        initial_source = (
            "ESP32-CAM"
            if current_source == "esp32"
            else "Phone Camera"
        )

        self.source_spinner = Spinner(
            text=initial_source,
            values=("Phone Camera", "ESP32-CAM"),
            size_hint=(1, 0.12)
        )

        self.source_spinner.bind(
            text=self.on_source_selected
        )

        self.source_status = Label(
            text="Phone Camera is currently selected.",
            font_size="15sp",
            halign="center",
            valign="middle",
            size_hint=(1, 0.35)
        )

        back_button = Button(
            text="BACK TO MAIN SCREEN",
            size_hint=(1, 0.12)
        )

        back_button.bind(
            on_press=self.go_back
        )

        layout.add_widget(title)
        layout.add_widget(source_label)
        layout.add_widget(self.source_spinner)
        layout.add_widget(self.source_status)
        layout.add_widget(back_button)

        self.add_widget(layout)

    def on_source_selected(self, spinner, selected_text):

        if selected_text == "Phone Camera":
            requested_source = "phone"
        else:
            requested_source = "esp32"

        if requested_source == self.current_source:
            return

        if self.on_source_change:
            accepted, message = self.on_source_change(
                requested_source
            )

            self.source_status.text = message

            if accepted:
                self.current_source = requested_source
            else:
                self.source_spinner.text = (
                    "ESP32-CAM"
                    if self.current_source == "esp32"
                    else "Phone Camera"
                )

    def go_back(self, instance):
        if self.on_back:
            self.on_back()
