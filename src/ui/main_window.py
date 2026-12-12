"""Окно tkinter. Тонкий слой: все решения принимает Presenter."""
import tkinter as tk
from tkinter import ttk

from src.ui.presenter import FORM_FIELDS, Presenter, Screen


class MainWindow(tk.Tk):
    def __init__(self, presenter: Presenter):
        super().__init__()
        self.presenter = presenter
        self.title("Генератор документов по шаблонам")
        self.geometry("960x600")
        self.entries: dict[str, tk.StringVar] = {}
        self.error_labels: dict[str, tk.Label] = {}
        self._build()
        self._show()

    def _build(self) -> None:
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(left, text="Шаблоны").pack(anchor="w")
        self.listbox = tk.Listbox(left, width=28, height=18)
        self.listbox.pack(fill=tk.Y, expand=True)
        for t in self.presenter.template_list():
            self.listbox.insert(tk.END, t.name)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.empty_label = ttk.Label(left, foreground="#7a5b00", wraplength=220,
                                     text=self.presenter.empty_templates_message() or "")
        self.empty_label.pack(anchor="w", pady=4)
        ttk.Button(left, text="История генераций", command=self._open_history).pack(anchor="w", pady=4)

        self.right = ttk.Frame(self, padding=12)
        self.right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.back_btn = ttk.Button(self.right, text="Назад", command=self._back)

        self.card = ttk.Frame(self.right)
        self.card_text = ttk.Label(self.card, justify="left")
        self.card_text.pack(anchor="w")
        ttk.Button(self.card, text="Заполнить реквизиты", command=self._open_form).pack(anchor="w", pady=8)

        self.form = ttk.Frame(self.right)
        for row, f in enumerate(FORM_FIELDS):
            ttk.Label(self.form, text=f.label + (" *" if f.required else "")).grid(
                row=row * 2, column=0, sticky="w", pady=(4, 0))
            var = tk.StringVar()
            var.trace_add("write", lambda *_: self._refresh_form())
            self.entries[f.name] = var
            entry = ttk.Entry(self.form, textvariable=var, width=48)
            entry.grid(row=row * 2, column=1, sticky="w")
            entry.bind("<FocusOut>", lambda _e, n=f.name: self._touch(n))
            err = tk.Label(self.form, fg="#b00020", font=("TkDefaultFont", 8))
            err.grid(row=row * 2 + 1, column=1, sticky="w")
            self.error_labels[f.name] = err

        base = len(FORM_FIELDS) * 2
        self.fmt = tk.StringVar(value="docx")
        ttk.Radiobutton(self.form, text="DOCX", variable=self.fmt, value="docx").grid(row=base, column=0, sticky="w", pady=8)
        ttk.Radiobutton(self.form, text="PDF", variable=self.fmt, value="pdf").grid(row=base, column=1, sticky="w")
        self.submit_btn = ttk.Button(self.form, text="Сформировать", command=self._submit, state="disabled")
        self.submit_btn.grid(row=base + 1, column=0, sticky="w")
        self.status = ttk.Label(self.form, text="", wraplength=520)
        self.status.grid(row=base + 2, column=0, columnspan=2, sticky="w", pady=6)
        self.preview = ttk.Label(self.form, justify="left", wraplength=620, relief="groove", padding=8)
        self.preview.grid(row=base + 3, column=0, columnspan=2, sticky="we", pady=6)

        self.history = ttk.Frame(self.right)
        self.tree = ttk.Treeview(self.history, columns=("date", "number", "tpl", "fmt", "status", "details"),
                                 show="headings", height=14)
        for col, title, width in (("date", "Дата", 140), ("number", "Номер", 110), ("tpl", "Шаблон", 180),
                                  ("fmt", "Формат", 70), ("status", "Статус", 80), ("details", "Файл / ошибка", 280)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width)
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.history_empty = ttk.Label(self.history, text="")
        self.history_empty.pack(anchor="w")
        ttk.Button(self.history, text="Экспорт в CSV для бухгалтерии", command=self._export).pack(anchor="w", pady=4)

    # --- обработчики ---

    def _values(self) -> dict[str, str]:
        return {name: var.get() for name, var in self.entries.items()}

    def _on_select(self, _event) -> None:
        sel = self.listbox.curselection()
        if sel:
            self.presenter.select_template(self.presenter.template_list()[sel[0]].id)
            self._show()

    def _open_form(self) -> None:
        if self.presenter.open_form():
            self._show()

    def _open_history(self) -> None:
        self.presenter.open_history()
        self._show()

    def _back(self) -> None:
        self.presenter.back()
        self._show()

    def _touch(self, name: str) -> None:
        self.presenter.touch(name)
        self._refresh_form()

    def _refresh_form(self) -> None:
        values = self._values()
        shown = self.presenter.visible_errors(values)
        for name, label in self.error_labels.items():
            label.config(text=shown.get(name, ""))
        self.submit_btn.config(state="normal" if self.presenter.can_submit(values) else "disabled")
        self.preview.config(text="\n".join(self.presenter.preview_lines(values)))

    def _submit(self) -> None:
        # D-03: показываем статус до конвертации, чтобы окно не выглядело зависшим.
        self.submit_btn.config(state="disabled")
        self.status.config(text="Формирую документ…", foreground="#333333")
        self.update_idletasks()
        result = self.presenter.submit(self._values(), self.fmt.get())
        if result.ok:
            self.status.config(text=result.message + (f": {result.path}" if result.path else ""),
                               foreground="#0a6b0a")
        else:
            self.status.config(text=result.message, foreground="#b00020")
            for name, label in self.error_labels.items():
                label.config(text=result.errors.get(name, ""))
        self._refresh_form()

    def _export(self) -> None:
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="история_генераций.csv")
        if path:
            count = self.presenter.export_history(path)
            self.history_empty.config(text=f"Экспортировано строк: {count}")

    def _show(self) -> None:
        screen = self.presenter.state.screen
        for frame in (self.card, self.form, self.history):
            frame.pack_forget()
        self.back_btn.pack_forget()
        if screen == Screen.LIST:
            self.card_text.config(text="Выберите шаблон в списке слева.")
            self.card.pack(anchor="nw")
        elif screen == Screen.CARD:
            self.card_text.config(text="\n".join(self.presenter.card_lines()))
            self.card.pack(anchor="nw")
            self.back_btn.pack(anchor="nw", pady=4)
        elif screen == Screen.FORM:
            self.form.pack(anchor="nw")
            self.back_btn.pack(anchor="nw", pady=4)
            self._refresh_form()
        elif screen == Screen.HISTORY:
            self.tree.delete(*self.tree.get_children())
            for row in self.presenter.history_rows():
                self.tree.insert("", tk.END, values=(row["created_at"], row["doc_number"], row["template"],
                                                     row["format"], row["status"], row["details"]))
            self.history_empty.config(text=self.presenter.history_empty_message() or "")
            self.history.pack(fill=tk.BOTH, expand=True)
            self.back_btn.pack(anchor="nw", pady=4)
