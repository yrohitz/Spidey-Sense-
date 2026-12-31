"""Spidey Sense public edition — local Windows desktop companion."""
from pathlib import Path
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sys, os, time, threading, queue, shutil, struct

from model import parse_command, new_task, ready, finish, save, load
from reminder_sound import SoundPlayer, import_sound, sound_path
from alert_mode import normal_desktop_available, notification_positions, show_alert
from buddy_assets import BUILTIN, validate_loop, saved_loop, import_local_loop

APP = Path(__file__).resolve().parent
DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'HeroRemindersPublic' / 'reminders.json'
ANIMATIONS = DATA.parent / 'animations'
SOUNDS = DATA.parent / 'sound'
BG = '#0b1018'
PANEL = '#131c29'
SURFACE = '#1a2636'
INPUT = '#0c1420'
BORDER = '#2a3a4e'
TXT = '#f1f4f9'
MUTED = '#9aabc1'
ACC = '#edc788'
TEAL = '#65c9bf'
VOID = '#010203'
FONT = 'Segoe UI' if sys.platform == 'win32' else 'DejaVu Sans'
def local_image(path):
    """Decode validated PNG, bound pixel allocation and ensure a real alpha cutout."""
    if path.stat().st_size > 12 * 1024 * 1024:
        raise ValueError('Choose a PNG under 12 MB.')
    with path.open('rb') as f:
        header = f.read(29)
    if len(header) < 29 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise ValueError('Choose a genuine PNG image.')
    width, height = struct.unpack('>II', header[16:24])
    if not (48 <= width <= 4096 and 48 <= height <= 4096) or width*height > 16_777_216:
        raise ValueError('Choose artwork between 48 and 4096 pixels in each dimension.')
    image = tk.PhotoImage(file=str(path), format="png")
    # Sample the decoded alpha mask; a rectangular opaque photo is not a cutout.
    xs = sorted(set([0, width-1] + [round(i*(width-1)/24) for i in range(25)]))
    ys = sorted(set([0, height-1] + [round(i*(height-1)/24) for i in range(25)]))
    if not any(image.transparency_get(x,y) for y in ys for x in xs):
        raise ValueError('This PNG is opaque. Use a character cutout with transparent surroundings.')
    return image

def parse_due_input(value,now=None):
    now=now or datetime.now()
    raw=value.strip()
    if ':' in raw and '-' not in raw and 'T' not in raw and ' ' not in raw:
        from datetime import time as clock
        try:instant=clock.fromisoformat(raw)
        except ValueError as exc:raise ValueError('Use HH:MM or YYYY-MM-DD HH:MM.') from exc
        if instant.tzinfo:raise ValueError('Use local time without timezone.')
        due=datetime.combine(now.date(),instant)
        if due<=now:due+=timedelta(days=1)
        return due
    return datetime.fromisoformat(raw)

def parse_clock_input(text,now=None):
    import re
    now=now or datetime.now()
    raw=text.strip()
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',raw):
        raise ValueError('Enter time as HH:MM (24-hour, e.g. 18:30).')
    hour,minute=map(int,raw.split(':'))
    due=now.replace(hour=hour,minute=minute,second=0,microsecond=0)
    if due<=now:due+=timedelta(days=1)
    return due

def resolved_date_text(due,now=None):
    now=now or datetime.now()
    label='Today' if due.date()==now.date() else 'Tomorrow' if due.date()==(now+timedelta(days=1)).date() else due.strftime('%A')
    return f'{label} · {due:%d %b %Y}'+(f' · {due:%H:%M:%S}' if due.second else '')

class App:
    def __init__(self, root):
        self.root = root
        self.root.title('Reminders')
        self.root.geometry('1030x745')
        self.root.minsize(865, 650)
        self.root.configure(bg=BG)
        try:
            self.state = load(DATA)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Reminders could not be loaded', str(exc))
            root.destroy()
            return
        self.active = None
        self.alerts = {}
        self.alert_retry = {}
        self.companion_visible_now = False
        self.companion_head = None
        self.sound_player = SoundPlayer()
        self.sound_timeout = None
        self.companion_window = None
        self.companion_photo = None
        self.companion_frames = []
        self.companion_enabled = tk.BooleanVar(value=bool(self.state.get('companion_enabled', True)))
        self.apps_enabled = tk.BooleanVar(value=not bool(self.state.get('app_companion_hidden',False)))
        self.sound_status = tk.StringVar(value='')
        self.update_sound_status()
        self.edit_id = None
        self.voice_results = queue.Queue()
        self.listening = False
        self.hero = tk.StringVar(value='Web Buddy')
        self.animation_status = tk.StringVar(value='Built-in original mascot')
        if saved_loop(ANIMATIONS,self.state.get('custom_animation')):
            self.animation_status.set('Local custom animation')
        self.voice = tk.BooleanVar(value=False)
        self.voice_language = tk.StringVar(value='Auto (Hindi / English)')
        self.title = tk.StringVar()
        default=(datetime.now().replace(second=0,microsecond=0)+timedelta(minutes=1))
        self.when = tk.StringVar(value=default.strftime('%Y-%m-%d %H:%M:%S'))
        self.clock_input = tk.StringVar(value=default.strftime('%H:%M'))
        self.resolved_date = tk.StringVar(value=resolved_date_text(default))
        self.clock_manual=True
        self.clock_sync=False
        self.repeat = tk.StringVar(value='Once')
        self.command = tk.StringVar()
        self.status = tk.StringVar(value='Keep Reminders open or minimized to receive alerts.')
        self.review = tk.StringVar(value='Choose a time and a sidekick.')
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        self.style.configure('Hero.Treeview', background=PANEL, fieldbackground=PANEL, foreground=TXT,
                             rowheight=48, font=(FONT, 10), borderwidth=0, relief='flat')
        self.style.configure('Hero.Treeview.Heading', background=SURFACE, foreground=MUTED,
                             font=(FONT, 9, 'bold'), relief='flat', borderwidth=0)
        self.style.map('Hero.Treeview', background=[('selected', '#31465d')], foreground=[('selected', TXT)])
        self.style.configure('Hero.Vertical.TScrollbar', troughcolor=PANEL, background=BORDER, borderwidth=0, arrowcolor=MUTED)
        self.build()
        self.refresh()
        self.update_review()
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(300, self.tick)
        self.root.after(450,self.sync_companion)
        self.clock_input.trace_add('write',self._clock_changed)
        self.when.trace_add('write',self._when_changed)
        for var in (self.title, self.when, self.repeat, self.hero):
            var.trace_add('write', lambda *_: self.update_review())

    def label(self, parent, text='', size=11, fg=TXT, bold=False, **kw):
        return tk.Label(parent, text=text, bg=parent['bg'], fg=fg,
                        font=(FONT, size, 'bold' if bold else 'normal'), **kw)

    def button(self, parent, text, cmd, accent=False, **kw):
        return tk.Button(parent, text=text, command=cmd, bg=ACC if accent else SURFACE,
                         fg='#111721' if accent else TXT, activebackground='#f5d7a9' if accent else BORDER,
                         activeforeground='#111721' if accent else TXT, relief='flat', bd=0,
                         highlightthickness=1, highlightbackground=ACC if accent else BORDER,
                         font=(FONT, 10, 'bold'), padx=13, pady=8, cursor='hand2', **kw)

    def entry(self, parent, var, **kw):
        return tk.Entry(parent, textvariable=var, background=INPUT, foreground=TXT,
                        insertbackground=TXT, relief='flat', bd=0, highlightthickness=1,
                        highlightbackground=BORDER, highlightcolor=ACC, font=(FONT, 12), **kw)

    def section(self, parent, title, number):
        bar = tk.Frame(parent, bg=parent['bg'])
        bar.pack(fill='x', pady=(0, 8))
        self.label(bar, number, 9, ACC, True).pack(side='left', padx=(0, 9))
        self.label(bar, title, 12, bold=True).pack(side='left')
        return bar

    def build(self):
        from simple_ui import build_simple
        build_simple(self)

    def _clock_changed(self,*_):
        if self.clock_sync:return
        self.clock_manual=True
        self.clock_sync=True
        try:
            due=parse_clock_input(self.clock_input.get())
            self.when.set(due.strftime('%Y-%m-%d %H:%M:%S'))
            self.resolved_date.set(resolved_date_text(due))
        except ValueError:
            self.when.set('')
            self.resolved_date.set('Enter HH:MM in 24-hour time.')
        finally:self.clock_sync=False

    def _when_changed(self,*_):
        if self.clock_sync:return
        self.clock_sync=True
        try:
            due=datetime.fromisoformat(self.when.get())
            self.clock_input.set(due.strftime('%H:%M'))
            self.resolved_date.set(resolved_date_text(due))
            # Explicit edits/voice reminders preserve their date and seconds.
            self.clock_manual=False
        except ValueError:
            self.resolved_date.set('Enter HH:MM in 24-hour time.')
        finally:self.clock_sync=False

    def _set_default_clock(self):
        due=datetime.now().replace(second=0,microsecond=0)+timedelta(minutes=1)
        self.when.set(due.strftime('%Y-%m-%d %H:%M:%S'))
        self.clock_manual=True

    def quick_time(self, minutes):
        self.when.set((datetime.now()+timedelta(minutes=minutes)).strftime('%Y-%m-%d %H:%M:%S'))

    def _restart_companion(self):
        if self.companion_window is not None:
            try:self.companion_window.destroy()
            except tk.TclError:pass
        self.companion_window=None;self.companion_photo=None;self.companion_frames=[]
        self.companion_visible_now=False;self.companion_head=None
        self.sync_companion()

    def import_animation(self):
        selected=filedialog.askdirectory(parent=self.root,title='Select your authorized local animation folder')
        if not selected:return
        if not messagebox.askyesno('Local animation',
            'Only import artwork you created or have permission to use. Copy this animation into local private app storage?',parent=self.root):
            return
        name=None
        try:
            name=import_local_loop(selected,ANIMATIONS)
            folder=saved_loop(ANIMATIONS,name)
            if folder is None:raise ValueError('Animation copy could not be located.')
            paths,_,_=validate_loop(folder)
            # Decode through Tk and verify transparent surroundings before setting it.
            for path in paths:local_image(path)
            changed=dict(self.state,custom_animation=name)
            save(DATA,changed);self.state=changed
            self.animation_status.set('Local custom animation')
            self._restart_companion()
            self.status.set('Local animation imported. Your original mascot remains available in Settings.')
        except (ValueError,OSError,tk.TclError) as exc:
            if name:
                folder=saved_loop(ANIMATIONS,name)
                if folder and self.state.get('custom_animation')!=name:shutil.rmtree(folder,ignore_errors=True)
            messagebox.showerror('Animation not changed',str(exc),parent=self.root)

    def restore_animation(self):
        try:
            changed=dict(self.state)
            changed.pop('custom_animation',None)
            save(DATA,changed);self.state=changed
            self.animation_status.set('Built-in original mascot')
            self._restart_companion()
            self.status.set('Original Web Buddy restored.')
        except OSError as exc:
            messagebox.showerror('Could not restore animation',str(exc),parent=self.root)

    def update_review(self):
        title=self.title.get().strip()
        if title:
            self.review_label.configure(text=f'{title[:65]}  •  {self.when.get()}  •  {self.hero.get()} / {self.repeat.get()}')
        else:
            self.review_label.configure(text='Enter a task and time.')

    def persist(self):
        save(DATA,self.state)

    def _save_companion(self):
        self.state['companion_enabled']=bool(self.companion_enabled.get())
        self.state.pop('companion_top',None)
        self.state.pop('browser_companion_hidden',None)
        self.state['app_companion_hidden']=not bool(self.apps_enabled.get())
        try:self.persist()
        except OSError as exc:self.status.set('Could not save companion settings: '+str(exc))

    def reset_companion_position(self):
        self.state['companion_position']=[max(0,self.root.winfo_screenwidth()-240-24),0]
        if self.companion_window is not None and self.companion_window.winfo_exists():
            self.companion_window.geometry(f"240x250+{self.state['companion_position'][0]}+0")
        if self.alerts:self._layout_alerts()
        self._save_companion()
        self.status.set('Web Buddy moved to top-right. Drag him to reposition.')

    def companion_hide(self):
        self.companion_enabled.set(False)
        self.sync_companion()

    def restore_companion(self):
        self.companion_enabled.set(True)
        self.apps_enabled.set(True)
        self.sync_companion()
        self.status.set('Web Buddy restored on desktop and over regular apps.')

    def apps_visibility(self,enabled=None):
        if enabled is not None:self.apps_enabled.set(bool(enabled))
        if self.apps_enabled.get():
            self.restore_companion()
            return
        self._save_companion()
        self.status.set('Web Buddy will show over other apps.' if self.apps_enabled.get()
                        else 'Web Buddy hidden over apps; he remains on the desktop.')

    def sync_companion(self):
        self._save_companion()
        if not self.companion_enabled.get():
            if self.companion_window is not None:
                try:self.companion_window.destroy()
                except tk.TclError:pass
            self.companion_window=None;self.companion_photo=None;self.companion_frames=[]
            self.companion_visible_now=False
            self._layout_alerts()
            return
        if self.companion_window is not None and self.companion_window.winfo_exists():
            return
        # The bundled loop is entirely original; optional custom animation is
        # imported from local authorized frames and never fetched remotely.
        folder=saved_loop(ANIMATIONS,self.state.get('custom_animation')) or BUILTIN
        try:
            paths,anchors,head_anchors=validate_loop(folder)
            self.companion_frames=[tk.PhotoImage(file=str(path),format='png') for path in paths]
            self.companion_photo=self.companion_frames[0]
        except (OSError,ValueError,tk.TclError) as exc:
            self.companion_frames=[]
            if folder!=BUILTIN:
                # A missing/corrupted custom loop must not break the default mascot.
                self.status.set('Custom animation unavailable; using original mascot.')
                self.animation_status.set('Built-in original mascot')
                try:
                    paths,anchors,head_anchors=validate_loop(BUILTIN)
                    self.companion_frames=[tk.PhotoImage(file=str(path),format='png') for path in paths]
                    self.companion_photo=self.companion_frames[0]
                except (OSError,ValueError,tk.TclError) as fallback:
                    self.status.set('Original animation could not load: '+str(fallback))
                    self.companion_enabled.set(False);self._save_companion();return
            else:
                self.status.set('Companion animation could not load: '+str(exc))
                self.companion_enabled.set(False);self._save_companion();return
        w=tk.Toplevel(self.root); self.companion_window=w
        w.withdraw(); w.overrideredirect(True); w.configure(bg=VOID)
        w.attributes('-topmost',False)
        if sys.platform=='win32':
            try:w.wm_attributes('-transparentcolor',VOID)
            except tk.TclError:pass
        W,H=240,250
        sw,sh=w.winfo_screenwidth(),w.winfo_screenheight()
        pos=self.state.get('companion_position',[max(0,sw-W-24),0])
        if pos==[max(0,sw-500-24),0]:pos=[max(0,sw-W-24),0]
        try:x,y=map(int,pos)
        except (ValueError,TypeError,OverflowError):x,y=max(0,sw-W-24),0
        x=max(0,min(x,max(0,sw-W)));y=max(0,min(y,max(0,sh-H)))
        w.geometry(f'{W}x{H}+{x}+{y}')
        c=tk.Canvas(w,width=W,height=H,bg=VOID,highlightthickness=0)
        c.pack(fill='both',expand=True)
        image=self.companion_photo
        canvas_left=0
        center=120
        web_drop=71
        self.companion_head=(canvas_left+head_anchors[0][0],web_drop+head_anchors[0][1])
        c.create_line(center,0,canvas_left+anchors[0],web_drop+19,fill='#d6e0ee',width=1,tags=('drag','web'))
        c.create_image(canvas_left,web_drop,image=image,anchor='nw',tags=('drag','buddy'))
        # No quote or visible chrome. A short click over a regular app
        # hides the overlay over all apps; a drag moves him without hiding him.
        menu=tk.Menu(w,tearoff=False)
        menu.add_command(label='Show over other apps',command=lambda:self.apps_visibility(True))
        menu.add_command(label='Hide over other apps',command=lambda:self.apps_visibility(False))
        menu.add_separator()
        menu.add_command(label='Hide everywhere',command=self.companion_hide)
        def context_menu(event):
            try:menu.tk_popup(event.x_root,event.y_root)
            finally:menu.grab_release()
        c.tag_bind('drag','<Button-3>',context_menu)
        offset=[0,0]
        start=[0,0]
        moved=[False]
        press_surface=['other']
        last_context=['other']
        def press(e):
            offset[:]=[e.x_root-w.winfo_x(),e.y_root-w.winfo_y()]
            start[:]=[e.x_root,e.y_root]
            moved[0]=False
            press_surface[0]=last_context[0]
        def move(e):
            if not moved[0] and max(abs(e.x_root-start[0]),abs(e.y_root-start[1]))<6:return
            moved[0]=True
            xx=max(0,min(e.x_root-offset[0],max(0,sw-W)))
            yy=max(0,min(e.y_root-offset[1],max(0,sh-H)))
            w.geometry(f'{W}x{H}+{xx}+{yy}')
            if self.alerts:self._layout_alerts()
        def release(e):
            if moved[0] or max(abs(e.x_root-start[0]),abs(e.y_root-start[1]))>=6:
                # A drag never changes the app visibility preference.
                self.state['companion_position']=[w.winfo_x(),w.winfo_y()]
                self._save_companion()
            elif press_surface[0]=='app':
                self.apps_visibility(False)
        c.tag_bind('drag','<ButtonPress-1>',press)
        c.tag_bind('drag','<B1-Motion>',move)
        c.tag_bind('drag','<ButtonRelease-1>',release)
        # Escape is not a global hide hotkey.
        
        w.update_idletasks()
        try:
            from desktop_mode import controller
            native=controller(w)
        except Exception as exc:
            native=None
            self.status.set('Desktop/app mode unavailable: '+str(exc))
        if native is None:
            # Fail closed: unlike regular alert overlays, the persistent
            # decoration must not cover applications if desktop detection fails.
            w.destroy();self.companion_window=None;self.companion_photo=None;self.companion_frames=[]
            self.status.set('Web Buddy requires Windows desktop/app detection.')
            return
        from desktop_mode import companion_visible
        foreground,native_show,native_visible=native
        # Do not map even briefly over an unrelated foreground window.
        native_show(False)
        mapped=[False]
        visible=[False]
        previous_context=['other']
        def visibility_tick():
            if self.companion_window is not w or not w.winfo_exists():return
            try:
                last_context[0]=foreground()
                want=companion_visible(last_context[0],not self.apps_enabled.get())
                if want and not mapped[0]:
                    w.deiconify();mapped[0]=True
                actual=native_visible()
                if want!=actual or (want and last_context[0]!=previous_context[0]):
                    native_show(want)
                previous_context[0]=last_context[0]
                observed=bool(want and native_visible())
                if observed!=visible[0]:
                    visible[0]=observed
                    self.companion_visible_now=observed
                    if self.alerts:self._layout_alerts()
            except Exception:
                last_context[0]='other'
                try:native_show(False)
                except Exception:pass
                visible[0]=False
                self.companion_visible_now=False
            w.after(150,visibility_tick)
        visibility_tick()
        # Swing through the original or imported local frames. Pause
        # the index while hidden, and use a balanced 15 fps for laptop performance.
        frame_index=[0]
        def animate():
            if self.companion_window is not w or not w.winfo_exists():return
            if visible[0]:
                i=frame_index[0]
                c.itemconfigure('buddy',image=self.companion_frames[i])
                c.coords('web',center,0,canvas_left+anchors[i],web_drop+19)
                self.companion_head=(canvas_left+head_anchors[i][0],web_drop+head_anchors[i][1])
                if self.alerts:self._layout_alerts()
                frame_index[0]=(i+1)%len(self.companion_frames)
                w.after(67,animate)
            else:
                w.after(200,animate)
        animate()

    def preference(self):
        self.state['hero']=self.hero.get()
        self.state['voice']=False
        try:self.persist()
        except OSError as exc:self.status.set('Could not save settings: '+str(exc))

    def parse(self):
        try:
            title,due,repeat=parse_command(self.command.get())
            self.title.set(title)
            self.when.set(due.strftime('%Y-%m-%d %H:%M:%S'))
            self.repeat.set(repeat)
            self.status.set('Review the task and time, then select + Add task.')
        except ValueError as exc:
            messagebox.showinfo('Check your command',str(exc),parent=self.root)

    def voice_typing(self):
        self.command_entry.focus_set()
        self.status.set('Press Win+H to dictate using Windows voice typing, then Review. Windows handles that audio.')
        if sys.platform != 'win32':
            messagebox.showinfo('Voice typing','Win+H is available on Windows. Type your command here instead.',parent=self.root)

    def voice_installed(self):
        try:
            from voice_input import voice_ready, MODEL_DIR
            return voice_ready() and (MODEL_DIR/'model.bin').is_file()
        except (ImportError,OSError):
            return False

    def update_voice_note(self):
        ready_for_voice=self.voice_installed()
        self.voice_note.configure(
            text=('Local voice ready • records only when you press Speak.' if ready_for_voice
                  else 'Offline microphone: one-time Set up voice, then restart. Win+H works separately.'),
            fg=TEAL if ready_for_voice else MUTED)

    def open_voice_setup(self):
        if sys.platform != 'win32':
            messagebox.showinfo('Local voice setup','Run Setup-Voice.bat on Windows, or use the instructions in READ-ME.txt.',parent=self.root)
            return
        setup=APP/'Setup-Voice.bat'
        if not setup.is_file():
            messagebox.showerror('Setup missing','Extract the complete archive.',parent=self.root);return
        try:
            os.startfile(str(setup))
            self.status.set('Complete the optional setup, then close and reopen the app.')
        except OSError as exc:
            messagebox.showerror('Could not open setup',str(exc),parent=self.root)

    def listen(self):
        if self.listening:return
        if not self.voice_installed():
            self.voice_typing()
            messagebox.showinfo('Voice is not configured',
                'Set up voice once to record locally in Hindi or English. Restart the app afterward.\n\n'
                'Alternatively, focus the command field and press Win+H to use Windows voice typing.',
                parent=self.root)
            self.command_entry.focus_set()
            return
        try:
            from voice_input import listen
        except ImportError:
            self.voice_typing()
            return
        self.listening=True
        self.micbtn.configure(text='Listening…',state='disabled')
        self.status.set('Listening for a short command in Hindi, English or Hinglish…')
        lang={'Auto (Hindi / English)':'auto','English':'en','Hindi':'hi'}[self.voice_language.get()]
        def worker():
            try:
                self.voice_results.put(('ok',listen(language=lang,seconds=8,progress=lambda msg:self.voice_results.put(('progress',str(msg))))))
            except Exception as exc:
                self.voice_results.put(('error',str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def add(self):
        try:
            title=self.title.get().strip()
            if not title or len(title)>240:raise ValueError('Enter a task of 1–240 characters.')
            if self.clock_manual:
                due=parse_clock_input(self.clock_input.get())
                previous=datetime.fromisoformat(self.when.get()) if self.when.get() else due
                if due.date()!=previous.date():
                    if not messagebox.askyesno('Time has passed',
                        'That time has now passed. Add for '+due.strftime('%d %b %Y at %H:%M')+' instead?',parent=self.root):
                        return
                self.clock_sync=True
                try:
                    self.when.set(due.strftime('%Y-%m-%d %H:%M:%S'))
                    self.resolved_date.set(resolved_date_text(due))
                finally:self.clock_sync=False
            else:
                due=parse_due_input(self.when.get())
            if due.tzinfo or due<=datetime.now():raise ValueError('Choose a future local date and time.')
            if due>datetime.now()+timedelta(days=366):raise ValueError('Choose a time within the next year.')
            task=new_task(title,due,self.hero.get(),self.repeat.get())
            existing=next((t for t in self.state['tasks'] if t['id']==self.edit_id),None)
            if existing:task['id']=existing['id']
            # Persist before replacing the displayed task list.
            changed=dict(self.state,tasks=[t for t in self.state['tasks'] if t is not existing]+[task],
                         hero=self.hero.get(),voice=False)
            save(DATA,changed);self.state=changed
            self.refresh();self.clear_editor()
            self.status.set('Reminder set for '+due.strftime('%d %b, %I:%M:%S %p')+'.')
        except (ValueError,OSError) as exc:
            messagebox.showerror('Check reminder', str(exc), parent=self.root)

    def clear_editor(self):
        self.edit_id=None
        self.savebtn.configure(text='+ Add task')
        self.cancelbtn.pack_forget()
        self.title.set('');self.command.set('')
        self._set_default_clock();self.repeat.set('Once')

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        tasks=sorted(self.state['tasks'],key=lambda t:t['due'])
        self.count.configure(text=f'{len(tasks)} scheduled')
        self.no_tasks.configure(text='' if tasks else 'No reminders yet. Your next one starts here.')
        if tasks:
            first=tasks[0]
            self.next_title.configure(text=first['title'])
            self.next_due.configure(text=datetime.fromisoformat(first['due']).strftime('%a, %d %b · %I:%M %p')+' · '+first['hero'])
        else:
            self.next_title.configure(text='All clear')
            self.next_due.configure(text='Add a reminder to see it here.')
        for t in tasks:
            due=datetime.fromisoformat(t['due'])
            when=due.strftime('%d %b %H:%M:%S')
            self.tree.insert('','end',iid=t['id'],text=t['title'],values=(when,))
        self.selected_detail()

    def selected(self):
        ids=self.tree.selection()
        return next((t for t in self.state['tasks'] if ids and t['id']==ids[0]),None)

    def selected_detail(self):
        t=self.selected()
        text=(f"{t['hero']} · {t['repeat']}\n{t['title']}" if t else 'Select a reminder to edit its time, title or character.')
        self.selected_note.configure(text=text[:300])

    def edit(self):
        t=self.selected()
        if not t:return
        if self._alert_active(t['id']):
            self.status.set('Finish or snooze the visible reminder before editing.');return
        self.edit_id=t['id'];self.title.set(t['title']);self.when.set(t['due'].replace('T',' '))
        self.hero.set('Web Buddy');self.repeat.set(t['repeat'])
        self.savebtn.configure(text='Save changes')
        self.cancelbtn.pack(side='left',padx=6)
        self.title_entry.focus_set()

    def delete(self):
        t=self.selected()
        if t and not self._alert_active(t['id']) and messagebox.askyesno('Delete reminder?',t['title'],parent=self.root):
            changed=dict(self.state,tasks=[x for x in self.state['tasks'] if x['id']!=t['id']])
            try:save(DATA,changed);self.state=changed
            except OSError as exc:messagebox.showerror('Could not delete',str(exc),parent=self.root);return
            self.refresh()
            if self.edit_id==t['id']:self.clear_editor()

    def history(self):
        w=tk.Toplevel(self.root)
        w.title('Reminder history')
        w.configure(bg='#f5f6f8');w.geometry('580x430')
        self.label(w,'Delivered reminders',20,fg='#242d3b',bold=True).pack(anchor='w',padx=18,pady=18)
        l=tk.Listbox(w,bg='white',fg='#242d3b',font=(FONT,11),relief='flat',selectbackground='#dbeaff',selectforeground='#242d3b')
        l.pack(fill='both',expand=True,padx=18,pady=(0,16))
        for h in self.state['history']:
            l.insert('end',datetime.fromisoformat(h.get('shown_at',h['at'])).strftime('%d %b %H:%M:%S')+'  •  '+h['title'])
        if not self.state['history']:l.insert('end','No delivered reminders yet.')

    def tick(self):
        try:
            try:
                kind,result=self.voice_results.get_nowait()
                if kind=='progress':
                    self.status.set(result)
                else:
                    self.listening=False
                    self.micbtn.configure(text='●  Speak',state='normal')
                    if kind=='ok' and result:
                        self.command.set(result)
                        self.parse()
                    else:
                        self.command_entry.focus_set()
                        self.status.set('Voice unavailable. Use the Win+H typing button or type manually.')
                        messagebox.showinfo('Voice input',result or 'No speech recognized. Try again or press Win+H.',parent=self.root)
            except queue.Empty:pass
            except Exception as exc:self.status.set('Voice input error: '+str(exc))
            self.deliver_due()
        except Exception as exc:
            # A callback failure must not permanently stop polling reminders.
            self.status.set('Reminder check will retry: '+str(exc))
        finally:
            try:self.root.after(250,self.tick)
            except tk.TclError:pass

    def deliver_due(self,now=None):
        now=now or datetime.now()
        if not normal_desktop_available():
            # Do not consume reminders while the secure/locked desktop is active.
            return
        for task in ready(self.state,now):
            task_id=task['id']
            if self._alert_active(task_id):continue
            if self.alert_retry.get(task_id,0)>time.monotonic():continue
            try:
                self.popup(task)
                self.alert_retry.pop(task_id,None)
            except Exception as exc:
                self.status.set('Reminder could not open; retrying: '+str(exc))
                self.alert_retry[task_id]=time.monotonic()+2

    def test_reminder(self):
        try:
            due=datetime.now()+timedelta(seconds=10)
            t=new_task('Test reminder',due,'Web Buddy','Once')
            changed=dict(self.state,tasks=list(self.state['tasks'])+[t])
            save(DATA,changed);self.state=changed;self.refresh()
            self.status.set('Test reminder due at '+due.strftime('%H:%M:%S')+'. Minimize this window now.')
        except (ValueError,OSError) as exc:
            messagebox.showerror('Could not create test',str(exc),parent=self.root)

    def current_sound(self):
        choice=self.state.get('reminder_sound')
        if choice=='off':return None
        if choice:
            return sound_path(SOUNDS,choice)
        return None

    def update_sound_status(self):
        path=self.current_sound()
        if path:
            name=self.state.get('reminder_sound_name') or path.name
            self.sound_status.set('Sound: '+str(name)[:64])
        else:self.sound_status.set('Sound: none')

    def choose_sound(self):
        chosen=filedialog.askopenfilename(parent=self.root,title='Choose your reminder sound',
                       filetypes=[('WAV / MP3','*.wav *.mp3'),('WAV','*.wav'),('MP3','*.mp3')])
        if not chosen:return
        try:
            name=import_sound(Path(chosen),SOUNDS)
            changed=dict(self.state,reminder_sound=name,reminder_sound_name=Path(chosen).name)
            save(DATA,changed);self.state=changed
            self.update_sound_status()
            self.status.set('Sound saved locally. Plays only when reminders are due.')
        except (OSError,ValueError) as exc:
            messagebox.showerror('Could not import sound',str(exc),parent=self.root)

    def disable_sound(self):
        try:
            changed=dict(self.state,reminder_sound='off')
            save(DATA,changed);self.state=changed
            self.stop_reminder_sound()
            self.update_sound_status()
            self.status.set('Reminder sound disabled.')
        except OSError as exc:messagebox.showerror('Could not save setting',str(exc),parent=self.root)

    def play_reminder_sound(self):
        self.stop_reminder_sound()
        path=self.current_sound()
        if not path:return
        try:
            self.sound_player.play(path)
            # Prevent a long chosen track from turning a short reminder into music playback.
            self.sound_timeout=self.root.after(9000,self.stop_reminder_sound)
        except (OSError,ValueError) as exc:
            self.status.set('Text reminder shown; sound unavailable: '+str(exc))

    def stop_reminder_sound(self):
        if self.sound_timeout is not None:
            try:self.root.after_cancel(self.sound_timeout)
            except tk.TclError:pass
            self.sound_timeout=None
        self.sound_player.stop()

    def _alert_active(self,task_id):
        return task_id in self.alerts

    def _layout_alerts(self):
        if not self.alerts:return
        sw,sh=self.root.winfo_screenwidth(),self.root.winfo_screenheight()
        head=None
        prefer_left=True
        companion=getattr(self,'companion_window',None)
        relative_head=getattr(self,'companion_head',None)
        if companion is not None and relative_head and getattr(self,'companion_visible_now',False):
            try:
                if companion.winfo_exists():
                    head=(companion.winfo_x()+relative_head[0],companion.winfo_y()+relative_head[1])
                    prefer_left=companion.winfo_x()+companion.winfo_width()/2>=sw/2
            except tk.TclError:pass
        windows=list(self.alerts.values())
        sizes=[getattr(w,'alert_size',(200,30)) for w in windows]
        for w,(width,height),(x,y) in zip(windows,sizes,notification_positions(sw,sh,sizes,head,prefer_left)):
            geometry=f'{width}x{height}+{x}+{y}'
            # Avoid redundant native geometry requests as the head pauses.
            if getattr(w,'alert_geometry',None)!=geometry:
                w.geometry(geometry);w.alert_geometry=geometry

    def preview(self):
        if not self._alert_active('preview'):
            self.popup({'title':'Drink water','id':'preview'},True)

    def popup(self,task,preview=False):
        task_id=task['id']
        if self._alert_active(task_id):return
        w=tk.Toplevel(self.root)
        try:
            self._build_popup(w,task,preview)
        except Exception:
            self.alerts.pop(task_id,None)
            try:w.destroy()
            except tk.TclError:pass
            raise

    def _build_popup(self,w,task,preview):
        task_id=task['id']
        self.active=task
        w.withdraw()
        w.overrideredirect(True)
        w.attributes('-topmost',True)
        # A color-keyed transparent window contains only small text glyphs.
        # Dark one-pixel outline provides contrast on pale or dark wallpapers.
        # No visible card, border, heading or close button.
        w.configure(bg=VOID)
        if sys.platform=='win32':
            w.wm_attributes('-transparentcolor',VOID)
        canvas=tk.Canvas(w,bg=VOID,highlightthickness=0,bd=0,
                         relief='flat',cursor='hand2')
        canvas.pack(fill='both',expand=True)
        title=task['title']
        display=title if len(title)<=120 else title[:117]+'…'
        style=(FONT,12 if len(display)<64 else 11,'normal')
        # Shadow/outline pixels are themselves text, not a colored rectangle.
        for dx,dy in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
            canvas.create_text(4+dx,4+dy,text=display,fill='#20232a',font=style,
                               width=260,anchor='nw',justify='left',tags='body')
        main=canvas.create_text(4,4,text=display,fill='#ffffff',font=style,
                                width=260,anchor='nw',justify='left',tags='body')
        canvas.update_idletasks()
        bbox=canvas.bbox('body')
        if not bbox:raise OSError('Text could not be rendered.')
        width=max(16,min(280,int(bbox[2])+4))
        height=max(18,int(bbox[3])+4)
        w.alert_size=(width,height)
        self.alerts[task_id]=w
        closed=False
        dismiss_timer=[None]
        shown_at=None
        def action(minutes=None,automatic=False):
            nonlocal closed
            if closed:return
            if not preview and not (automatic and not normal_desktop_available()):
                import copy
                changed=copy.deepcopy(self.state)
                changed_task=next((t for t in changed['tasks'] if t['id']==task_id),None)
                if changed_task:
                    # Auto-dismiss means the reminder was delivered, not proof
                    # that the task itself was done. History is labeled accordingly.
                    finish(changed,changed_task,datetime.now(),snooze=minutes)
                    if minutes is None and changed['history']:
                        # Record actual mapped time and intended due time, not only dismissal.
                        changed['history'][0]['due']=changed_task['due'] if changed_task['repeat']!='Daily' else task['due']
                        changed['history'][0]['shown_at']=(shown_at or datetime.now()).isoformat(timespec='seconds')
                    try:save(DATA,changed)
                    except OSError as exc:
                        self.status.set('Could not save reminder: '+str(exc))
                        messagebox.showerror('Reminder not saved',str(exc),parent=w)
                        return
                    self.state=changed
                    self.refresh()
                    if self.edit_id==task_id:self.clear_editor()
            closed=True
            if dismiss_timer[0] is not None:
                try:w.after_cancel(dismiss_timer[0])
                except tk.TclError:pass
            self.alerts.pop(task_id,None)
            w.destroy()
            self.active=None
            self._layout_alerts()
            if not any(k!='preview' for k in self.alerts):self.stop_reminder_sound()

        menu=tk.Menu(w,tearoff=False)
        menu.add_command(label='Dismiss',command=action)
        if not preview:menu.add_command(label='Snooze 5 minutes',command=lambda:action(5))
        def context(event):
            try:menu.tk_popup(event.x_root,event.y_root)
            finally:menu.grab_release()
        # Tk canvas tags restrict dismissal to the text, not the absent card.
        canvas.tag_bind('body','<Button-1>',lambda _:action())
        canvas.tag_bind('body','<Button-3>',context)
        w.bind('<Escape>',lambda _:action(5) if not preview else action())
        self._layout_alerts()
        show_alert(w)
        shown_at=datetime.now()
        # Start dismiss timer before optional audio, so failed sound never blocks text.
        dismiss_timer[0]=w.after(9000,lambda:action(automatic=True))
        if not preview:
            self.status.set('Reminder shown at '+shown_at.strftime('%H:%M:%S')+'.')
            try:self.play_reminder_sound()
            except Exception as exc:self.status.set('Text reminder shown; sound unavailable: '+str(exc))

    def close(self):
        if messagebox.askyesno('Stop Spidey Sense?',
             'Closing stops alerts until you reopen the app. Minimize instead to keep them active. Close anyway?',
             parent=self.root):
            self.stop_reminder_sound()
            self.root.destroy()

if __name__=='__main__':
    root=tk.Tk()
    lock=None
    if sys.platform=='win32':
        import msvcrt
        DATA.parent.mkdir(parents=True,exist_ok=True)
        lock=open(DATA.parent/'running.lock','a+b')
        # Open at a fixed byte, write once for new locks and do not grow on launches.
        if lock.seek(0,os.SEEK_END)==0:
            lock.write(b'0');lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            messagebox.showinfo('Already running','Spidey Sense is already open or minimized.')
            root.destroy();lock.close();sys.exit(0)
    app=App(root)
    root.mainloop()
    if lock:lock.close()
