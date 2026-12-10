"""Painel Windows 2×2 com prévias ao vivo das contas, sem alterar o cliente."""
import ctypes
import json
import os
import queue
import sys
import threading
import time
import traceback
from ctypes import wintypes as w
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox

import win32_input as win
from window_registry import WindowRegistry,PROFILE_NAMES,window_pid
from dwm_preview import DwmAPI,Thumbnail,fit_rect
from window_activation import activate_game

BG='#09121d';PANEL='#111f2e';TEXT='#e9f2fa';MUTED='#8da4b9';ACCENT='#82e3bd'
COLORS=('#e5be73','#90c2ff','#d7a3f7','#81d7b5')
KEYS=('terceira','swethc','erza','alfeim')
PRIVATE=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AikaMultiview'
win.user32.GetAncestor.argtypes=[w.HWND,w.UINT];win.user32.GetAncestor.restype=w.HWND


class Viewer:
    def __init__(self,root):
        self.root=root;self.api=DwmAPI();self.closed=False;self.pending_layout=None
        self.stop=threading.Event();self.refresh_requested=threading.Event();self.results=queue.Queue(maxsize=1)
        self.activation_results=queue.Queue(maxsize=1);self.activation_busy=False;self.notice='';self.notice_until=0
        self.characters={key:dict(nome=PROFILE_NAMES[key],hwnd=0) for key in KEYS}
        self.registry=WindowRegistry(self.characters,PRIVATE/'windows.json')
        self.tiles={};self.thumbnails={};self.sources={};self.choices={};self.enlarged=None
        self.topmost=tk.BooleanVar(value=False);self.fullscreen=False;self.windowed_state=None;self.windowed_geometry=None
        self.fill=tk.BooleanVar(value=True);self.selectors_visible=False
        root.title('Aika — Visão das quatro contas');root.geometry('1280x840');root.minsize(760,520);root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW',self.close);root.bind('<F11>',self.toggle_fullscreen);root.bind('<Escape>',self.escape)
        root.report_callback_exception=self.callback_error
        style=ttk.Style();style.theme_use('clam')
        style.configure('Aika.TCombobox',fieldbackground=PANEL,background='#22364a',foreground=TEXT,arrowcolor=ACCENT)
        style.map('Aika.TCombobox',fieldbackground=[('readonly','#172c3d')],foreground=[('readonly',TEXT)],selectbackground=[('readonly','#172c3d')],selectforeground=[('readonly',TEXT)])
        root.option_add('*TCombobox*Listbox.background',PANEL);root.option_add('*TCombobox*Listbox.foreground',TEXT)
        root.option_add('*TCombobox*Listbox.selectBackground','#2b475e');root.option_add('*TCombobox*Listbox.selectForeground',TEXT)
        header=tk.Frame(root,bg=BG);header.pack(fill='x',padx=6,pady=3)
        brand=tk.Frame(header,bg=BG);brand.pack(side='left')
        tk.Label(brand,text='AIKA / MULTIVIEW',font=('Segoe UI',12,'bold'),fg=TEXT,bg=BG).pack(anchor='w')
        for caption,command in [('Atualizar',self.refresh),('Janelas',self.toggle_selectors),('Mosaico',self.mosaic),('Tela cheia · F11',self.toggle_fullscreen)]:
            button=self.button(header,caption,command,small=True);button.pack(side='right',padx=(4,0))
            if caption.startswith('Tela cheia'):self.fullscreen_button=button
            if caption=='Janelas':self.selectors_button=button
        tk.Checkbutton(header,text='Sempre visível',variable=self.topmost,command=lambda:root.attributes('-topmost',self.topmost.get()),
                       bg=BG,fg=MUTED,selectcolor=PANEL,activebackground=BG,activeforeground=TEXT,font=('Segoe UI',9)).pack(side='right',padx=4)
        tk.Checkbutton(header,text='Preencher',variable=self.fill,command=self.schedule_layout,
                       bg=BG,fg=MUTED,selectcolor=PANEL,activebackground=BG,activeforeground=TEXT,font=('Segoe UI',9)).pack(side='right',padx=4)
        self.status=tk.Label(root,text='Identificando as janelas…',fg=MUTED,bg=BG,font=('Segoe UI',9),anchor='w')
        self.status.pack(side='bottom',fill='x',padx=7,pady=2)
        self.grid=tk.Frame(root,bg=BG);self.grid.pack(fill='both',expand=True,padx=1,pady=0)
        for i,key in enumerate(KEYS):
            tile=tk.Frame(self.grid,bg=PANEL,highlightbackground='#253a4e',highlightthickness=1)
            tile.grid(row=i//2,column=i%2,sticky='nsew',padx=1,pady=1)
            bar=tk.Frame(tile,bg=PANEL);bar.pack(fill='x',padx=6,pady=2)
            tk.Label(bar,text=PROFILE_NAMES[key],fg=COLORS[i],bg=PANEL,font=('Segoe UI',10,'bold')).pack(side='left')
            self.button(bar,'Abrir jogo',lambda k=key:self.activate(k),small=True).pack(side='right',padx=(4,0))
            self.button(bar,'Ampliar',lambda k=key:self.enlarge(k),small=True).pack(side='right')
            selected=tk.StringVar(value='Aguardando janela')
            combo=ttk.Combobox(tile,textvariable=selected,state='readonly',style='Aika.TCombobox',font=('Segoe UI',9))
            combo.bind('<<ComboboxSelected>>',lambda e,k=key:self.assign(k))
            canvas=tk.Canvas(tile,bg='#050b12',highlightthickness=0)
            canvas.pack(fill='both',expand=True,padx=1,pady=(0,1));canvas.bind('<Double-Button-1>',lambda e,k=key:self.activate(k))
            canvas.bind('<Configure>',lambda e:self.schedule_layout())
            caption=canvas.create_text(15,18,text='Aguardando o Aika',fill=MUTED,font=('Segoe UI',12),anchor='nw')
            self.tiles[key]=dict(frame=tile,canvas=canvas,caption=caption,selected=selected,combo=combo)
        for index in (0,1):self.grid.rowconfigure(index,weight=1,uniform='row');self.grid.columnconfigure(index,weight=1,uniform='col')
        if '--maximized' in sys.argv:root.state('zoomed')
        root.update_idletasks();self.hwnd=int(win.user32.GetAncestor(root.winfo_id(),2))
        root.bind('<Configure>',lambda e:self.schedule_layout() if e.widget is root else None)
        root.bind('<Map>',lambda e:self.schedule_layout() if e.widget is root else None)
        threading.Thread(target=self.discover,name='aika-multiview-janelas',daemon=True).start()
        root.after(100,self.poll)
        if '--fullscreen' in sys.argv:root.after(150,self.toggle_fullscreen)

    def button(self,parent,text,command,small=False):
        return tk.Button(parent,text=text,command=command,bg='#1d3042',fg=TEXT,activebackground='#2b475e',activeforeground=TEXT,
                         relief='flat',borderwidth=0,cursor='hand2',font=('Segoe UI',9 if small else 10),padx=8 if small else 14,pady=3 if small else 9)

    def discover(self):
        previous=None
        while not self.stop.is_set():
            try:
                windows=win.find_aika_windows();current=tuple(sorted((r['hwnd'],window_pid(r['hwnd'])) for r in windows))
                force=self.refresh_requested.is_set();self.refresh_requested.clear()
                if force or previous!=current:
                    self.registry.refresh(force=True);previous=current
                with self.registry.lock:bindings={k:dict(v) for k,v in self.registry.bindings.items()}
                result=dict(windows=[dict(r,pid=window_pid(r['hwnd'])) for r in windows],bindings=bindings,message=self.registry.status()['message'])
            except (OSError,RuntimeError,ValueError) as error:result=dict(error=str(error))
            try:self.results.put_nowait(result)
            except queue.Full:
                try:self.results.get_nowait()
                except queue.Empty:pass
                try:self.results.put_nowait(result)
                except queue.Full:pass
            self.stop.wait(2)

    def refresh(self):
        self.status.configure(text='Atualizando os vínculos das janelas…');self.refresh_requested.set()

    def toggle_selectors(self):
        self.selectors_visible=not self.selectors_visible
        for tile in self.tiles.values():
            if self.selectors_visible:tile['combo'].pack(fill='x',padx=6,pady=(0,3),before=tile['canvas'])
            else:tile['combo'].pack_forget()
        self.selectors_button.configure(text='Ocultar janelas' if self.selectors_visible else 'Janelas')
        self.schedule_layout()

    def poll(self):
        if self.closed:return
        try:
            key,source,error=self.activation_results.get_nowait();self.activation_busy=False
            self.record('abrir_jogo',personagem=PROFILE_NAMES[key],**source,ok=error is None,error=error)
            self.notify(error or ('Janela de '+PROFILE_NAMES[key]+' ativada.'))
            if error:self.refresh_requested.set()
        except queue.Empty:pass
        try:
            result=self.results.get_nowait()
            if 'error' in result:self.status.configure(text=result['error'])
            else:
                self.sources=result['bindings'];self.choices={}
                names={value.get('hwnd'):PROFILE_NAMES[key] for key,value in self.sources.items()}
                for window in result['windows']:
                    caption=f"{names.get(window['hwnd'],'Aika')} · PID {window['pid']} · janela {window['hwnd']}"
                    self.choices[caption]=window
                for key,tile in self.tiles.items():
                    tile['combo'].configure(values=list(self.choices))
                    value=self.sources.get(key,{})
                    tile['selected'].set(next((label for label,item in self.choices.items() if item['hwnd']==value.get('hwnd')),'Selecione uma janela do Aika'))
                self.schedule_layout()
        except queue.Empty:pass
        self.root.after(300,self.poll)

    def assign(self,key):
        value=self.choices.get(self.tiles[key]['selected'].get())
        if value:
            try:
                self.registry.assign(key,value['hwnd']);self.sources[key]=dict(hwnd=value['hwnd'],pid=value['pid']);self.schedule_layout()
            except (OSError,ValueError) as error:messagebox.showinfo('Vínculo da janela',str(error),parent=self.root)

    def schedule_layout(self):
        if not self.closed and self.pending_layout is None:self.pending_layout=self.root.after(60,self.layout)

    def layout(self):
        self.pending_layout=None
        if self.closed:return
        if not self.sync_destination():return
        count=0;diagnostic=[];errors=[]
        for key,tile in self.tiles.items():
            source=self.sources.get(key,{});hwnd=source.get('hwnd',0);pid=source.get('pid',0)
            thumbnail=self.thumbnails.get(key)
            if thumbnail and (thumbnail.source!=hwnd or thumbnail.pid!=pid or window_pid(hwnd)!=pid):
                try:thumbnail.close()
                except OSError:pass
                self.thumbnails.pop(key,None);thumbnail=None
            canvas=tile['canvas'];visible=self.enlarged is None or self.enlarged==key
            if not visible:
                if thumbnail:thumbnail.place((0,0,1,1),False)
                continue
            if not hwnd or not pid or window_pid(hwnd)!=pid:
                canvas.itemconfigure(tile['caption'],text='Aguardando esta conta\nUse a lista acima para selecionar uma janela.');continue
            try:
                size=win.get_client_size(hwnd)
                if thumbnail is None:
                    thumbnail=Thumbnail(self.api,self.hwnd,hwnd,pid);self.thumbnails[key]=thumbnail
                point=w.POINT(0,0)
                if not win.user32.ClientToScreen(canvas.winfo_id(),ctypes.byref(point)) or not win.user32.ScreenToClient(self.hwnd,ctypes.byref(point)):
                    raise OSError('Não foi possível posicionar a prévia.')
                bounds=point.x,point.y,point.x+canvas.winfo_width(),point.y+canvas.winfo_height()
                thumbnail.place(fit_rect(bounds,size,fill=self.fill.get()),not win.user32.IsIconic(self.hwnd))
                count+=1;canvas.itemconfigure(tile['caption'],text='')
                minimized=bool(win.user32.IsIconic(hwnd))
                diagnostic.append(dict(personagem=PROFILE_NAMES[key],hwnd=hwnd,pid=pid,size=size,thumbnail=thumbnail.handle,minimized=minimized))
            except (OSError,ValueError,RuntimeError) as error:
                errors.append(dict(personagem=PROFILE_NAMES[key],error=str(error)))
                canvas.itemconfigure(tile['caption'],text=str(error))
        base=f'{count} prévias conectadas · resolução dos jogos preservada · '+('mosaico 2×2' if self.enlarged is None else PROFILE_NAMES[self.enlarged])
        self.status.configure(text=(self.notice+' · '+base) if time.monotonic()<self.notice_until else base)
        try:
            PRIVATE.mkdir(parents=True,exist_ok=True)
            (PRIVATE/'status.json').write_text(json.dumps(dict(pid=os.getpid(),hwnd=self.hwnd,updated=time.time(),elevated=bool(ctypes.windll.shell32.IsUserAnAdmin()),fullscreen=self.fullscreen,fill=self.fill.get(),selectors_visible=self.selectors_visible,sources=diagnostic,errors=errors),ensure_ascii=False,indent=2),encoding='utf-8')
        except OSError:pass

    def activate(self,key):
        source=dict(self.sources.get(key,{}))
        if not source.get('pid') or window_pid(source.get('hwnd'))!=source['pid']:
            self.notify('Janela indisponível; atualizando os vínculos.');self.refresh_requested.set();return
        if self.activation_busy:return
        if self.topmost.get():self.topmost.set(False);self.root.attributes('-topmost',False)
        self.activation_busy=True;self.notify('Abrindo '+PROFILE_NAMES[key]+'…')
        def abrir():
            error=None
            try:activate_game(source['hwnd'],source['pid'])
            except (OSError,ValueError,RuntimeError) as exc:error=str(exc)
            self.activation_results.put((key,source,error))
        threading.Thread(target=abrir,name='aika-multiview-ativar',daemon=True).start()

    def notify(self,text):
        self.notice=text;self.notice_until=time.monotonic()+8;self.status.configure(text=text)

    def record(self,event,**details):
        try:
            PRIVATE.mkdir(parents=True,exist_ok=True)
            with (PRIVATE/'events.jsonl').open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(dict(at=time.time(),event=event,**details),ensure_ascii=False)+'\n')
        except OSError:pass

    def callback_error(self,kind,value,tb):
        self.record('erro_interface',error=''.join(traceback.format_exception(kind,value,tb)))
        self.notify('Falha na interface; diagnóstico salvo em AikaMultiview/events.jsonl.')

    def release_thumbnails(self):
        for thumbnail in self.thumbnails.values():
            try:thumbnail.close()
            except OSError:pass
        self.thumbnails.clear()

    def sync_destination(self):
        # Tk recria o wrapper nativo ao alternar -fullscreen. DWM não move os
        # registros para o HWND novo: libera os antigos e registra novamente.
        current=int(win.user32.GetAncestor(self.root.winfo_id(),2) or 0)
        if not current or not win.user32.IsWindow(current):return False
        if current!=self.hwnd:
            previous=self.hwnd;self.release_thumbnails();self.hwnd=current
            self.record('destino_recriado',previous_hwnd=previous,hwnd=current)
        return True

    def enlarge(self,key):
        self.enlarged=key
        for name,tile in self.tiles.items():
            tile['frame'].grid_remove()
            if name==key:tile['frame'].grid(row=0,column=0,rowspan=2,columnspan=2,sticky='nsew',padx=1,pady=1)
        self.schedule_layout()

    def mosaic(self):
        self.enlarged=None
        for i,key in enumerate(KEYS):self.tiles[key]['frame'].grid(row=i//2,column=i%2,rowspan=1,columnspan=1,sticky='nsew',padx=1,pady=1)
        self.schedule_layout()

    def toggle_fullscreen(self,event=None):
        entering=not self.fullscreen
        if entering:self.windowed_state=self.root.state();self.windowed_geometry=self.root.geometry()
        self.release_thumbnails()
        self.root.attributes('-fullscreen',entering);self.fullscreen=entering
        if not entering:
            self.root.state(self.windowed_state or 'normal')
            if self.windowed_state=='normal' and self.windowed_geometry:self.root.geometry(self.windowed_geometry)
        self.fullscreen_button.configure(text='Sair tela cheia · F11' if entering else 'Tela cheia · F11')
        self.root.after_idle(self.schedule_layout)

    def escape(self,event=None):
        if self.fullscreen:self.toggle_fullscreen()
        self.mosaic()

    def close(self):
        self.closed=True;self.stop.set()
        self.release_thumbnails();self.root.destroy()


def main():
    root=tk.Tk()
    try:Viewer(root);root.mainloop()
    except Exception as error:
        messagebox.showerror('Aika Multiview',str(error),parent=root);root.destroy()


if __name__=='__main__':main()
