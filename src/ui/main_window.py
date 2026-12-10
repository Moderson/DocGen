"""Окно tkinter. Тонкий слой: все решения принимает Presenter."""
import tkinter as tk
from tkinter import ttk

from src.ui.presenter import FORM_FIELDS, Presenter, Screen


class MainWindow(tk.Tk):
    def __init__(self, presenter: Presenter):
        super().__init__()
        self.presenter = presenter
        self.title("Генератор документов по шаблонам")
        self.geometry("900x560")
        self.entries: dict[str, tk.StringVar] = {}
        self.error_labels: dict[str, tk.Label] = {}
        self._build()
        self._show()

    def _build(self) -> None:
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(left, text="Шаблоны").pack(anchor="w")
        self.listbox = tk.Listbox(left, width=28, height=20)
        self.listbox.pack(fill=tk.Y, expand=True)
        for t in self.presenter.template_list():
            self.listbox.insert(tk.END, t.name)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        self.right = ttk.Frame(self, padding=12)
        self.right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.card = ttk.Frame(self.right)
        self.card_text = ttk.Label(self.card, justify="left")
        self.card_text.pack(anchor="w")
        ttk.Button(self.card, text="Заполнить реквизиты", command=self._open_form).pack(anchor="w", pady=8)

        self.form = ttk.Frame(self.right)
        for row, f in enumerate(FORM_FIELDS):
            ttk.Label(self.form, text=f.label + (" *" if f.required else "")).grid(row=row * 2, column=0, sticky="w", pady=(4, 0))
            var = tk.StringVar()
            var.trace_add("write", lambda *_: self._refresh_form())
            self.entries[f.name] = var
            ttk.Entry(self.form, textvariable=var, width=48).grid(row=row * 2, column=1, sticky="w")
            err = tk.Label(self.form, fg="#b00020", font=("TkDefaultFont", 8))
            err.grid(row=row * 2 + 1, column=1, sticky="w")
            self.error_labels[f.name] = err

        self.fmt = tk.StringVar(value="docx")
        ttk.Radiobutton(self.form, text="DOCX", variable=self.fmt, value="docx").grid(row=len(FORM_FIELDS) * 2, column=0, sticky="w", pady=8)
        ttk.Radiobutton(self.form, text="PDF", variable=self.fmt, value="pdf").grid(row=len(FORM_FIELDS) * 2, column=1, sticky="w")
        self.submit_btn = ttk.Button(self.form, text="Сформировать", command=self._submit, state="disabled")
        self.submit_btn.grid(row=len(FORM_FIELDS) * 2 + 1, column=0, sticky="w")
        self.status = ttk.Label(self.form, text="")
        self.status.grid(row=len(FORM_FIELDS) * 2 + 2, column=0, columnspan=2, sticky="w", pady=6)

        self.back_btn = ttk.Button(self.right, text="Назад", command=self._back)

    def _values(self) -> dict[str, str]:
        return {name: var.get() for name, var in self.entries.items()}

    def _on_select(self, _event) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        template = self.presenter.template_list()[sel[0]]
        self.presenter.select_template(template.id)
        self._show()

    def _open_form(self) -> None:
        if self.presenter.open_form():
            self._show()

    def _back(self) -> None:
        self.presenter.back()
        self._show()

    def _refresh_form(self) -> None:
        values = self._values()
        errors = self.presenter.check_form(values)
        for name, label in self.error_labels.items():
            label.config(text=errors.get(name, ""))
        self.submit_btn.config(state="normal" if self.presenter.can_submit(values) else "disabled")

    def _submit(self) -> None:
        result = self.presenter.submit(self._values(), self.fmt.get())
        if result.ok:
            self.status.config(text=f"Готово: {result.path}", foreground="#0a6b0a")
        else:
            self.status.config(text=result.message, foreground="#b00020")
            for name, label in self.error_labels.items():
                label.config(text=result.errors.get(name, ""))

    def _show(self) -> None:
        screen = self.presenter.state.screen
        for frame in (self.card, self.form):
            frame.pack_forget()
        self.back_btn.pack_forget()
        if screen == Screen.LIST:
            self.card_text.config(text="Выберите шаблон в списке слева.")
            self.card.pack(anchor="nw")
        elif screen == Screen.CARD:
            self.card_text.config(text="\n".join(self.presenter.card_lines()))
            self.card.pack(anchor="nw")
            self.back_btn.pack(anchor="nw", pady=4)
        else:
            self.form.pack(anchor="nw")
            self.back_btn.pack(anchor="nw", pady=4)
            self._refresh_form()
