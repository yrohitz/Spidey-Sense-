"""Minimal task manager: one add form + a dynamic list of reminders."""
import sys
import tkinter as tk
from tkinter import ttk

BG='#f5f6f8'
PANEL='#ffffff'
INK='#242d3b'
MUTED='#647184'
LINE='#dfe4eb'
BLUE='#2468ce'
BLUE_HOVER='#195ab8'
FONT='Segoe UI' if sys.platform=='win32' else 'DejaVu Sans'

def build_simple(self):
    root=self.root
    root.title('Reminders')
    root.configure(bg=BG)
    root.geometry('660x490')
    root.minsize(590,420)

    def label(parent,text='',size=10,color=INK,bold=False,**kwargs):
        return tk.Label(parent,text=text,font=(FONT,size,'bold' if bold else 'normal'),
                        fg=color,bg=parent['bg'],**kwargs)

    def button(parent,text,command,primary=False,**kwargs):
        return tk.Button(parent,text=text,command=command,bd=0,relief='flat',
                         bg=BLUE if primary else '#edf1f6',fg='white' if primary else INK,
                         activebackground=BLUE_HOVER if primary else '#e2e8f0',
                         activeforeground='white' if primary else INK,
                         font=(FONT,10,'bold' if primary else 'normal'),
                         highlightthickness=1,highlightbackground=BLUE if primary else LINE,
                         padx=11,pady=6,cursor='hand2',**kwargs)

    def entry(parent,var,**kwargs):
        return tk.Entry(parent,textvariable=var,fg=INK,bg=PANEL,insertbackground=INK,
                        relief='flat',bd=0,highlightthickness=1,highlightbackground=LINE,
                        highlightcolor=BLUE,font=(FONT,11),**kwargs)

    def frame(parent,bg=PANEL,**kwargs):return tk.Frame(parent,bg=bg,**kwargs)

    self.style.configure('Simple.Treeview',background=PANEL,fieldbackground=PANEL,foreground=INK,
                         rowheight=37,borderwidth=0,relief='flat',font=(FONT,11))
    self.style.configure('Simple.Treeview.Heading',background='#f1f4f8',foreground=MUTED,
                         relief='flat',borderwidth=0,font=(FONT,9,'bold'))
    self.style.map('Simple.Treeview',background=[('selected','#dbeaff')],foreground=[('selected',INK)])
    self.style.configure('Simple.TCombobox',padding=4,background='#edf1f6',fieldbackground=PANEL,
                         foreground=INK,arrowcolor=INK,font=(FONT,10))
    self.style.map('Simple.TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',INK)])
    self.style.configure('Simple.Vertical.TScrollbar',troughcolor=PANEL,background='#dbe2eb',
                         borderwidth=0,arrowcolor=MUTED)

    outer=frame(root,BG,padx=20,pady=17)
    outer.pack(fill='both',expand=True)
    header=frame(outer,BG)
    header.pack(fill='x',pady=(0,14))
    label(header,'Reminders',22,bold=True).pack(side='left')
    settings_window=[None]
    def settings():
        if settings_window[0] is not None and settings_window[0].winfo_exists():
            settings_window[0].lift();return
        w=tk.Toplevel(root);settings_window[0]=w
        w.title('Settings');w.configure(bg=BG);w.geometry('500x445')
        w.resizable(False,False)
        body=frame(w,BG,padx=20,pady=15);body.pack(fill='both',expand=True)
        label(body,'Web Buddy',13,bold=True).pack(anchor='w')
        for title,var,command in (
            ('Show on desktop',self.companion_enabled,self.sync_companion),
            ('Show over other apps',self.apps_enabled,self.apps_visibility)):
            tk.Checkbutton(body,text=title,variable=var,command=command,bg=BG,fg=INK,
                selectcolor=PANEL,activebackground=BG,activeforeground=INK,font=(FONT,10),
                highlightthickness=0).pack(anchor='w')
        restore=frame(body,BG);restore.pack(fill='x',pady=(4,9))
        button(restore,'Show Web Buddy',self.restore_companion,primary=True).pack(side='left')
        button(restore,'Reset position',self.reset_companion_position).pack(side='left',padx=6)
        label(body,'Animation',13,bold=True).pack(anchor='w')
        label(body,'',9,MUTED,textvariable=self.animation_status,wraplength=425).pack(anchor='w')
        art=frame(body,BG);art.pack(fill='x',pady=(3,9))
        button(art,'Import local animation',self.import_animation).pack(side='left')
        button(art,'Restore original',self.restore_animation).pack(side='left',padx=6)
        label(body,'Reminder sound',13,bold=True).pack(anchor='w')
        label(body,'',9,MUTED,textvariable=self.sound_status,wraplength=425,justify='left').pack(anchor='w',pady=(3,6))
        sounds=frame(body,BG);sounds.pack(fill='x')
        button(sounds,'Choose WAV / MP3',self.choose_sound).pack(side='left')
        button(sounds,'Disable',self.disable_sound).pack(side='left',padx=6)
        label(body,'Click Web Buddy over an app to hide him over apps. Drag to move.',9,MUTED,
              wraplength=425,justify='left').pack(anchor='w',pady=(11,0))
    button(header,'Settings',settings).pack(side='right')
    button(header,'Show Web Buddy',self.restore_companion).pack(side='right',padx=6)
    button(header,'History',self.history).pack(side='right',padx=6)
    button(header,'Test in 10s',self.test_reminder).pack(side='right')

    form=frame(outer,padx=14,pady=12,highlightbackground=LINE,highlightthickness=1)
    form.pack(fill='x')
    # Exactly one task entry and one local date-time entry, then a + button.
    label(form,'Task',10,MUTED).pack(anchor='w')
    self.title_entry=entry(form,self.title)
    self.title_entry.pack(fill='x',ipady=6,pady=(3,8))
    self.title_entry.bind('<Control-Return>',lambda _:self.add())
    row=frame(form);row.pack(fill='x')
    label(row,'Time (24h)',10,MUTED).pack(side='left',padx=(0,7))
    when_entry=entry(row,self.clock_input,width=7)
    when_entry.pack(side='left',ipady=5)
    when_entry.bind('<Return>',lambda _:self.add())
    self.savebtn=button(row,'+ Add task',self.add,True);self.savebtn.pack(side='right',padx=(8,0))
    self.cancelbtn=button(row,'Cancel',self.clear_editor)
    self.review_label=label(form,'',9,MUTED,anchor='w',justify='left')

    # Optional features only appear when the user chooses More.
    advanced_open=tk.BooleanVar(value=False)
    advanced=frame(form,'#f8fafc',padx=8,pady=8,highlightthickness=1,highlightbackground=LINE)
    summary=frame(form);summary.pack(fill='x',pady=(5,0))
    label(summary,'',9,MUTED,textvariable=self.resolved_date).pack(side='left')
    def toggle_advanced():
        if advanced_open.get():
            advanced.pack_forget();advanced_open.set(False);more.configure(text='More…')
        else:
            advanced.pack(fill='x',pady=(6,0));advanced_open.set(True);more.configure(text='Less')
    more=button(summary,'More…',toggle_advanced)
    more.pack(side='right')

    advanced_options=frame(advanced,'#f8fafc');advanced_options.pack(fill='x')
    label(advanced_options,'Repeat',9,MUTED).pack(side='left')
    ttk.Combobox(advanced_options,textvariable=self.repeat,values=('Once','Daily'),state='readonly',
                 style='Simple.TCombobox',width=7).pack(side='left',padx=(5,10))
    # Character metadata stays in saved reminders for compatibility, but
    # text-only notification cards no longer need a character picker.
    label(advanced,'Optional quick add (Hindi / English)',9,MUTED).pack(anchor='w',pady=(7,0))
    self.command_entry=entry(advanced,self.command)
    self.command_entry.pack(fill='x',ipady=5,pady=4)
    self.command_entry.bind('<Return>',lambda _:self.parse())
    qrow=frame(advanced,'#f8fafc');qrow.pack(fill='x')
    self.micbtn=button(qrow,'Speak',self.listen);self.micbtn.pack(side='left')
    button(qrow,'Win+H',self.voice_typing).pack(side='left',padx=4)
    ttk.Combobox(qrow,textvariable=self.voice_language,values=('Auto (Hindi / English)','English','Hindi'),
                 state='readonly',style='Simple.TCombobox',width=17).pack(side='left')
    button(qrow,'Review',self.parse,True).pack(side='right')
    qnote=frame(advanced,'#f8fafc');qnote.pack(fill='x',pady=(4,0))
    self.voice_note=label(qnote,'',8,MUTED,justify='left',wraplength=355,anchor='w')
    self.voice_note.pack(side='left',fill='x',expand=True)
    self.update_voice_note();self.voice_note.configure(fg=MUTED)
    button(qnote,'Set up voice',self.open_voice_setup).pack(side='right')

    foot=frame(outer,BG)
    foot.pack(side='bottom',fill='x',pady=(9,0))
    label(foot,'',8,MUTED,textvariable=self.status,anchor='w',wraplength=455,justify='left').pack(side='left',fill='x',expand=True)
    button(foot,'Minimize',root.iconify).pack(side='right')
    bar=frame(outer,BG);bar.pack(fill='x',pady=(14,5))
    label(bar,'Upcoming',14,bold=True).pack(side='left')
    self.count=label(bar,'',9,MUTED);self.count.pack(side='left',padx=8)
    button(bar,'Edit',self.edit).pack(side='right')
    button(bar,'Delete',self.delete).pack(side='right',padx=6)
    self.no_tasks=label(outer,'',9,MUTED,anchor='w')
    self.no_tasks.pack(side='bottom',fill='x',pady=(4,0))
    # Each + click creates exactly one row; no placeholder task boxes.
    listwrap=frame(outer,highlightthickness=1,highlightbackground=LINE)
    listwrap.pack(fill='both',expand=True)
    self.tree=ttk.Treeview(listwrap,columns=('due',),show='tree headings',selectmode='browse',
                           height=4,style='Simple.Treeview')
    self.tree.heading('#0',text='Task');self.tree.column('#0',width=325,minwidth=165)
    self.tree.heading('due',text='Due');self.tree.column('due',width=175,minwidth=125,stretch=False)
    scrollbar=ttk.Scrollbar(listwrap,command=self.tree.yview,style='Simple.Vertical.TScrollbar')
    self.tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side='right',fill='y')
    self.tree.pack(side='left',fill='both',expand=True)
    self.tree.bind('<Double-1>',lambda _:self.edit())
    self.tree.bind('<Return>',lambda _:self.edit())
    self.tree.bind('<<TreeviewSelect>>',lambda _:self.selected_detail())
    # Legacy controller fields remain available without duplicate next-card UI.
    self.selected_note=label(outer,'',9,MUTED,anchor='w',justify='left')
    self.next_title=label(outer)
    self.next_due=label(outer)
    self.title_entry.focus_set()
