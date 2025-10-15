import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import json
import os
import threading
import time
from datetime import datetime
import pygame
from pydub import AudioSegment
import io

def log(message):
    """Simple logger with timestamps"""
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{timestamp}] {message}")

class AudioChannel:
    def __init__(self, channel_id):
        self.channel_id = channel_id
        self.file_path = None
        self.volume = 1.0
        self.is_playing = False
        self.sound = None
        self.channel = None
        self.loop_lock = threading.Lock()
        self.audio_segment = None  # Store the full audio for seeking
        self.start_time = 0.0
        self.play_offset = 0.0
        self.sound_length = 0.0
        self.loop_thread = None
        self.should_loop = False
        log(f"Ch{self.channel_id}: Initialized")
        
    def load_file(self, file_path):
        try:
            # Load with pydub for seeking capability
            self.audio_segment = AudioSegment.from_file(file_path)
            
            # Also load as pygame sound for playback
            # Convert to wav in memory for pygame
            wav_io = io.BytesIO()
            self.audio_segment.export(wav_io, format='wav')
            wav_io.seek(0)
            self.sound = pygame.mixer.Sound(wav_io)
            
            self.file_path = file_path
            self.sound_length = len(self.audio_segment) / 1000.0  # Convert ms to seconds
            log(f"Ch{self.channel_id}: Loaded {os.path.basename(file_path)} ({self.sound_length:.1f}s)")
            return True
        except Exception as e:
            log(f"Ch{self.channel_id}: Error loading {file_path}: {e}")
            return False
    
    def play(self, start_time=0.0, initial_volume=None):
        if self.sound and self.audio_segment:
            with self.loop_lock:
                if initial_volume is not None:
                    self.volume = initial_volume
                
                # Stop if already playing
                if self.is_playing and self.channel:
                    self.should_loop = False
                    self.channel.stop()
                    time.sleep(0.05)
                
                # If we need to seek, create a new sound starting from that position
                if start_time > 0:
                    start_ms = int(start_time * 1000)
                    # Get length of audio
                    audio_length_ms = len(self.audio_segment)
                    
                    # Make sure start time is within bounds
                    start_ms = start_ms % audio_length_ms
                    
                    # Create a segment that starts at offset
                    # Only add a few loops to avoid exceeding WAV size limit
                    segment_from_offset = self.audio_segment[start_ms:]
                    # Add just 3 repetitions for seamless transitions, then rely on manual looping
                    looped_segment = segment_from_offset + (self.audio_segment * 3)
                    
                    # Convert to pygame sound
                    wav_io = io.BytesIO()
                    looped_segment.export(wav_io, format='wav')
                    wav_io.seek(0)
                    current_sound = pygame.mixer.Sound(wav_io)
                    
                    self.play_offset = start_time
                    self.sound_length = len(self.audio_segment) / 1000.0
                    
                    log(f"Ch{self.channel_id}: Seeking to {start_time:.1f}s with manual looping")
                else:
                    # No offset, use original sound
                    current_sound = self.sound
                    self.play_offset = 0.0
                
                self.start_time = time.time() - self.play_offset
                
                # Play once, then manual loop will take over
                self.channel = current_sound.play()
                
                if self.channel:
                    self.channel.set_volume(self.volume)
                    self.is_playing = True
                    self.should_loop = True
                    
                    # Start manual loop monitoring
                    if self.loop_thread is None or not self.loop_thread.is_alive():
                        self.loop_thread = threading.Thread(target=self._manual_loop, daemon=True)
                        self.loop_thread.start()
                    
                    log(f"Ch{self.channel_id}: Started playing at volume {self.volume:.2f}")
    
    def _manual_loop(self):
        """Monitor playback and restart when needed"""
        while self.should_loop and self.is_playing:
            time.sleep(0.1)
            if self.channel and not self.channel.get_busy():
                # Track finished, restart from beginning
                if self.should_loop and self.is_playing:
                    with self.loop_lock:
                        # Restart with the original sound (from beginning)
                        self.channel = self.sound.play()
                        if self.channel:
                            self.channel.set_volume(self.volume)
                            # Update timing to reflect looping back to start
                            self.start_time = time.time()
                            self.play_offset = 0.0
    
    def stop(self):
        with self.loop_lock:
            self.should_loop = False
            self.is_playing = False
            if self.channel:
                self.channel.stop()
            log(f"Ch{self.channel_id}: Stopped")
    
    def set_volume(self, volume):
        """Set volume from 0.0 to 1.0"""
        self.volume = max(0.0, min(1.0, volume))
        if self.channel and self.is_playing:
            self.channel.set_volume(self.volume)
            log(f"Ch{self.channel_id}: Setting volume to {int(self.volume * 100)}")
    
    def get_volume(self):
        """Get volume as 0.0 to 1.0"""
        return self.volume
    
    def get_current_time(self):
        """Get current playback position in seconds"""
        if self.channel and self.is_playing:
            # Calculate elapsed time since we started playing
            elapsed = time.time() - self.start_time
            # Account for initial offset
            current_pos = elapsed
            # Account for looping
            if self.sound_length > 0:
                current_pos = current_pos % self.sound_length
            return current_pos
        return 0.0

class MacroDialog(tk.Toplevel):
    def __init__(self, parent, channel_states):
        super().__init__(parent)
        self.title("Save Macro")
        self.geometry("650x600")
        self.result = None
        self.channel_states = channel_states
        
        # Dark theme colors - MUST BE FIRST
        self.bg_dark = '#1e1e2e'
        self.bg_medium = '#2d2d44'
        self.fg_light = '#cdd6f4'
        self.purple_accent = '#b4a7d6'
        
        self.configure(bg=self.bg_dark)
        
        # Force clam theme
        style = ttk.Style(self)
        style.theme_use('clam')
        
        # Style configuration
        style.configure('TButton', font=('Consolas', 9, 'bold'),
                       background=self.bg_medium, foreground=self.fg_light)
        style.map('TButton', background=[('active', self.purple_accent)])
        
        style.configure('TCheckbutton', font=('Consolas', 9),
                       background=self.bg_dark, foreground=self.fg_light)
        
        style.configure('TLabel', font=('Consolas', 9),
                       background=self.bg_dark, foreground=self.fg_light)
        
        style.configure('TFrame', background=self.bg_dark)
        
        style.configure('TLabelframe', background=self.bg_dark,
                       foreground=self.fg_light, borderwidth=2)
        
        style.configure('TLabelframe.Label', font=('Consolas', 9, 'bold'),
                       background=self.bg_dark, foreground=self.purple_accent)
        
        style.configure('TCombobox', font=('Consolas', 9),
                       fieldbackground=self.bg_medium, foreground=self.fg_light,
                       background=self.bg_medium, arrowcolor=self.purple_accent)
        
        style.map('TCombobox',
                 fieldbackground=[('readonly', self.bg_medium)],
                 selectbackground=[('readonly', self.bg_medium)])
        
        # Name input
        name_frame = ttk.Frame(self, padding="10")
        name_frame.pack(fill=tk.X)
        ttk.Label(name_frame, text="Macro Name:").pack(side=tk.LEFT, padx=5)
        
        self.name_entry = tk.Entry(name_frame, width=30, 
                                   font=('Consolas', 9),
                                   bg=self.bg_medium, fg=self.fg_light,
                                   insertbackground=self.fg_light)
        self.name_entry.pack(side=tk.LEFT, padx=5)
        self.name_entry.focus()
        
        # Instructions
        ttk.Label(self, text="Configure channels (Start: seek time in seconds, From: continue from another channel):", 
                  padding="10").pack()
        
        # Channel selection
        channels_frame = ttk.LabelFrame(self, text="Channel Configuration", 
                                       padding="10")
        channels_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Add scrollbar with dark theme
        canvas = tk.Canvas(channels_frame, bg=self.bg_dark, highlightthickness=0)
        scrollbar = ttk.Scrollbar(channels_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        self.channel_configs = []
        for i, state in enumerate(channel_states):
            frame = ttk.Frame(scrollable_frame, relief=tk.GROOVE, borderwidth=1)
            frame.pack(fill=tk.X, pady=2, padx=2)
            
            # Include checkbox
            include_var = tk.BooleanVar(value=state['is_playing'])
            cb = ttk.Checkbutton(frame, variable=include_var, text=f"Ch {i+1}:")
            cb.grid(row=0, column=0, padx=5, sticky=tk.W)
            
            # Show what's on this channel
            if state['file_path']:
                filename = os.path.basename(state['file_path'])
            else:
                filename = "Empty"
            
            ttk.Label(frame, text=filename, width=22).grid(row=0, column=1, padx=5, sticky=tk.W)
            
            # Action dropdown
            action_var = tk.StringVar(value="Play" if state['is_playing'] else "Stop")
            action_combo = ttk.Combobox(frame, textvariable=action_var, 
                                       values=["Play", "Stop"], width=8, state="readonly")
            action_combo.grid(row=0, column=2, padx=5)
            
            # Volume input
            ttk.Label(frame, text="Vol:").grid(row=0, column=3, padx=(10,2))
            volume_var = tk.StringVar(value=f"{state['volume']:.2f}")
            volume_entry = tk.Entry(frame, textvariable=volume_var, width=5,
                                   font=('Consolas', 9),
                                   bg=self.bg_medium, fg=self.fg_light,
                                   insertbackground=self.fg_light)
            volume_entry.grid(row=0, column=4, padx=2)
            
            # Start time input
            ttk.Label(frame, text="Start:").grid(row=0, column=5, padx=(10,2))
            start_time_var = tk.StringVar(value="0")
            start_time_entry = tk.Entry(frame, textvariable=start_time_var, width=5,
                                       font=('Consolas', 9),
                                       bg=self.bg_medium, fg=self.fg_light,
                                       insertbackground=self.fg_light)
            start_time_entry.grid(row=0, column=6, padx=2)
            ttk.Label(frame, text="s").grid(row=0, column=7, padx=(0,5))
            
            # Continue from channel dropdown
            ttk.Label(frame, text="From:").grid(row=0, column=8, padx=(5,2))
            continue_var = tk.StringVar(value="None")
            continue_combo = ttk.Combobox(frame, textvariable=continue_var,
                                         values=["None"] + [f"Ch{j+1}" for j in range(10)],
                                         width=5, state="readonly")
            continue_combo.grid(row=0, column=9, padx=2)
            
            self.channel_configs.append({
                'include': include_var,
                'action': action_var,
                'volume': volume_var,
                'start_time': start_time_var,
                'continue_from': continue_var
            })
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Buttons
        button_frame = ttk.Frame(self, padding="10")
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Select All",
                   command=self.select_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Deselect All",
                   command=self.deselect_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Save",
                   command=self.save).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel",
                   command=self.cancel).pack(side=tk.RIGHT, padx=5)
        
        # Make modal
        self.transient(parent)
        self.grab_set()
    
    def select_all(self):
        for config in self.channel_configs:
            config['include'].set(True)
    
    def deselect_all(self):
        for config in self.channel_configs:
            config['include'].set(False)
    
    def save(self):
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showwarning("Warning", "Please enter a macro name")
            return
        
        macro_config = []
        for i, config in enumerate(self.channel_configs):
            if config['include'].get():
                try:
                    start_time = float(config['start_time'].get())
                except ValueError:
                    start_time = 0.0
                
                try:
                    volume = float(config['volume'].get())
                    volume = max(0.0, min(1.0, volume))
                except ValueError:
                    volume = 1.0
                
                continue_from = config['continue_from'].get()
                if continue_from != "None":
                    continue_from_idx = int(continue_from[2:]) - 1
                else:
                    continue_from_idx = None
                
                macro_config.append({
                    'channel_idx': i,
                    'action': config['action'].get(),
                    'volume': volume,
                    'start_time': start_time,
                    'continue_from': continue_from_idx
                })
        
        if not macro_config:
            messagebox.showwarning("Warning", "Please select at least one channel")
            return
        
        self.result = {
            'name': name,
            'config': macro_config
        }
        self.destroy()
    
    def cancel(self):
        self.destroy()

class TTRPGMixer:
    def __init__(self, root):
        self.root = root
        self.root.title("TTRPG Sound Mixer - made by Nocthonax")
        self.root.geometry("1200x700")
        
        # Initialize pygame mixer with more channels
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(10)  # Support 10 simultaneous sounds
        log("Pygame mixer initialized with 10 channels")
        
        # Create 10 audio channels
        self.channels = [AudioChannel(i) for i in range(10)]
        
        # Macro storage
        self.macros = {}
        
        self.create_ui()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def on_close(self):
        pygame.mixer.quit()
        self.root.destroy()
        
    def create_ui(self):
        # Configure custom style with purple theme and monospace font
        style = ttk.Style()
        
        # Set monospace font for the entire application
        default_font = ('Consolas', 9)  # Monospace font
        button_font = ('Consolas', 9, 'bold')
        
        # Configure dark theme with purple accents
        style.theme_use('clam')
        
        # Colors
        bg_dark = '#1e1e2e'  # Dark background
        bg_medium = '#2d2d44'  # Medium background
        fg_light = '#cdd6f4'  # Light text
        purple_accent = '#b4a7d6'  # Purple accent
        purple_dark = '#8b7fb8'  # Darker purple
        
        # Button styles
        style.configure('TButton', 
                       font=button_font,
                       background=bg_medium,
                       foreground=fg_light,
                       borderwidth=1,
                       focuscolor='none')
        style.map('TButton',
                 background=[('active', purple_accent), ('pressed', purple_dark)])
        
        # Label styles
        style.configure('TLabel', 
                       font=default_font,
                       background=bg_dark,
                       foreground=fg_light)
        
        # Frame styles
        style.configure('TFrame', background=bg_dark)
        style.configure('TLabelframe', 
                       background=bg_dark,
                       foreground=fg_light,
                       borderwidth=2)
        style.configure('TLabelframe.Label', 
                       font=button_font,
                       background=bg_dark,
                       foreground=purple_accent)
        
        # Entry styles
        style.configure('TEntry',
                       font=default_font,
                       fieldbackground=bg_medium,
                       foreground=fg_light,
                       borderwidth=1)
        
        # Spinbox styles
        style.configure('TSpinbox',
                       font=default_font,
                       fieldbackground=bg_medium,
                       foreground=fg_light,
                       arrowcolor=purple_accent)
        
        # Combobox styles
        style.configure('TCombobox',
                       font=default_font,
                       fieldbackground=bg_medium,
                       foreground=fg_light,
                       arrowcolor=purple_accent)
        
        # Scale (slider) styles - PURPLE!
        style.configure('Horizontal.TScale',
                       background=bg_dark,
                       troughcolor=bg_medium,
                       borderwidth=0,
                       sliderrelief='flat')
        style.map('Horizontal.TScale',
                 background=[('active', purple_accent)],
                 troughcolor=[('active', bg_medium)])
        
        # Configure root window
        self.root.configure(bg=bg_dark)
        
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # Left side - Channel controls
        channels_frame = ttk.LabelFrame(main_frame, text="Channels", padding="10")
        channels_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5)
        
        self.channel_widgets = []
        for i in range(10):
            self.create_channel_control(channels_frame, i)
        
        # Right side - Macros
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5)
        
        # Fade time control
        fade_frame = ttk.LabelFrame(right_frame, text="Transition Settings", padding="10")
        fade_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(fade_frame, text="Fade Time (seconds):").pack(side=tk.LEFT, padx=5)
        self.fade_time_var = tk.DoubleVar(value=2.0)
        fade_spinbox = ttk.Spinbox(fade_frame, from_=0.5, to=10.0, increment=0.5, 
                                    textvariable=self.fade_time_var, width=10)
        fade_spinbox.pack(side=tk.LEFT, padx=5)
        
        # Macros frame
        macros_frame = ttk.LabelFrame(right_frame, text="Macros", padding="10")
        macros_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Macro buttons grid with dark background
        self.macro_buttons_frame = tk.Frame(macros_frame, bg=bg_dark)
        self.macro_buttons_frame.pack(fill=tk.BOTH, expand=True)
        
        # Macro controls
        macro_controls = ttk.Frame(macros_frame)
        macro_controls.pack(fill=tk.X, pady=5)
        
        ttk.Button(macro_controls, text="Save Current as Macro", 
                   command=self.save_macro).pack(side=tk.LEFT, padx=5)
        ttk.Button(macro_controls, text="Delete Macro", 
                   command=self.delete_macro).pack(side=tk.LEFT, padx=5)
        ttk.Button(macro_controls, text="Load Preset File", 
                   command=self.load_preset_file).pack(side=tk.LEFT, padx=5)
        ttk.Button(macro_controls, text="Save Preset File", 
                   command=self.save_preset_file).pack(side=tk.LEFT, padx=5)
        
        # Master controls
        master_frame = ttk.LabelFrame(right_frame, text="Master Controls", padding="10")
        master_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(master_frame, text="Stop All", 
                   command=self.stop_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(master_frame, text="Fade Out All", 
                   command=self.fade_out_all).pack(side=tk.LEFT, padx=5)
        
        self.refresh_macro_buttons()
    
    def create_channel_control(self, parent, channel_id):
        frame = ttk.Frame(parent)
        frame.grid(row=channel_id, column=0, sticky=(tk.W, tk.E), pady=2)
        
        # Channel label
        label = ttk.Label(frame, text=f"Ch {channel_id + 1}:", width=8)
        label.pack(side=tk.LEFT, padx=2)
        
        # File path display with dark background
        file_var = tk.StringVar(value="No file loaded")
        file_label = tk.Label(frame, textvariable=file_var, width=35, 
                             relief=tk.SUNKEN, anchor='w',
                             bg='#2d2d44', fg='#cdd6f4', font=('Consolas', 9))
        file_label.pack(side=tk.LEFT, padx=2)
        
        # Load button
        load_btn = ttk.Button(frame, text="Load", width=6,
                              command=lambda: self.load_file(channel_id))
        load_btn.pack(side=tk.LEFT, padx=2)
        
        # Play/Stop button
        play_var = tk.StringVar(value="Play")
        play_btn = ttk.Button(frame, textvariable=play_var, width=6,
                              command=lambda: self.toggle_play(channel_id))
        play_btn.pack(side=tk.LEFT, padx=2)
        
        # Volume control - will be purple from style
        volume_var = tk.DoubleVar(value=1.0)
        
        def volume_callback(v, ch_id=channel_id):
            """Isolated volume callback"""
            try:
                vol = float(v)
                self.channels[ch_id].set_volume(vol)
            except:
                pass
        
        volume_scale = ttk.Scale(frame, from_=0.0, to=1.0, orient=tk.HORIZONTAL,
                                 variable=volume_var, 
                                 command=volume_callback,
                                 style='Horizontal.TScale')
        volume_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        self.channel_widgets.append({
            'file_var': file_var,
            'play_var': play_var,
            'volume_var': volume_var
        })
    
    def load_file(self, channel_id):
        file_path = filedialog.askopenfilename(
            title=f"Load file for Channel {channel_id + 1}",
            filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.flac *.m4a"), ("All Files", "*.*")]
        )
        if file_path:
            if self.channels[channel_id].load_file(file_path):
                filename = os.path.basename(file_path)
                self.channel_widgets[channel_id]['file_var'].set(filename)
            else:
                messagebox.showerror("Error", f"Could not load {file_path}")
    
    def toggle_play(self, channel_id):
        channel = self.channels[channel_id]
        if channel.is_playing:
            channel.stop()
            self.channel_widgets[channel_id]['play_var'].set("Play")
        else:
            if channel.sound:
                target_vol = self.channel_widgets[channel_id]['volume_var'].get()
                channel.volume = target_vol
                channel.play()
                self.channel_widgets[channel_id]['play_var'].set("Stop")
            else:
                messagebox.showwarning("Warning", "No file loaded!")
    
    def stop_all(self):
        for i, channel in enumerate(self.channels):
            channel.stop()
            self.channel_widgets[i]['play_var'].set("Play")
    
    def fade_out_all(self):
        fade_ms = int(self.fade_time_var.get() * 1000)
        
        def fade():
            steps = 50
            step_time = fade_ms / 1000.0 / steps
            
            start_vols = [ch.get_volume() for ch in self.channels]
            
            for step in range(steps + 1):
                progress = step / steps
                
                for i, channel in enumerate(self.channels):
                    if channel.is_playing:
                        vol = start_vols[i] * (1 - progress)
                        channel.set_volume(vol)
                        self.root.after(0, lambda idx=i, v=vol: 
                                      self.channel_widgets[idx]['volume_var'].set(v))
                
                time.sleep(step_time)
            
            for i, channel in enumerate(self.channels):
                channel.stop()
                self.root.after(0, lambda idx=i: 
                              self.channel_widgets[idx]['play_var'].set("Play"))
        
        threading.Thread(target=fade, daemon=True).start()
    
    def save_macro(self):
        channel_states = []
        for i, channel in enumerate(self.channels):
            channel_states.append({
                'file_path': channel.file_path,
                'volume': channel.get_volume(),
                'is_playing': channel.is_playing
            })
        
        dialog = MacroDialog(self.root, channel_states)
        self.root.wait_window(dialog)
        
        if dialog.result:
            name = dialog.result['name']
            config = dialog.result['config']
            
            macro_data = {'actions': []}
            
            for item in config:
                i = item['channel_idx']
                macro_data['actions'].append({
                    'channel_idx': i,
                    'action': item['action'],
                    'file_path': self.channels[i].file_path,
                    'volume': item['volume'],
                    'start_time': item.get('start_time', 0.0),
                    'continue_from': item.get('continue_from', None)
                })
            
            self.macros[name] = macro_data
            self.refresh_macro_buttons()
    
    def delete_macro(self):
        if not self.macros:
            messagebox.showinfo("Info", "No macros to delete")
            return
        
        name = simpledialog.askstring("Delete Macro", 
                                         f"Enter macro name:\n{', '.join(self.macros.keys())}")
        if name and name in self.macros:
            del self.macros[name]
            self.refresh_macro_buttons()
    
    def apply_macro(self, name):
        if name not in self.macros:
            return
        
        macro = self.macros[name]
        fade_ms = int(self.fade_time_var.get() * 1000)
        
        if 'actions' not in macro:
            messagebox.showinfo("Info", "Old macro format")
            return
        
        def crossfade():
            steps = 50
            step_time = fade_ms / 1000.0 / steps
            
            log(f"\n=== APPLYING MACRO: {name} ===")
            
            # First, capture the current timestamps of channels that will be continued
            channel_timestamps = {}
            for action in macro['actions']:
                continue_from = action.get('continue_from')
                if continue_from is not None:
                    channel_timestamps[continue_from] = self.channels[continue_from].get_current_time()
                    log(f"Captured Ch{continue_from} timestamp: {channel_timestamps[continue_from]:.2f}s")
            
            # Build fade lists
            fade_out_info = []
            fade_in_info = []
            
            for action in macro['actions']:
                i = action['channel_idx']
                
                if action['action'] == 'Stop':
                    if self.channels[i].is_playing:
                        fade_out_info.append({
                            'idx': i,
                            'start_vol': self.channels[i].get_volume()
                        })
                        log(f"Will fade OUT channel {i}")
                
                elif action['action'] == 'Play':
                    # Load file if needed
                    if action['file_path'] and self.channels[i].file_path != action['file_path']:
                        if self.channels[i].load_file(action['file_path']):
                            filename = os.path.basename(action['file_path'])
                            self.root.after(0, lambda idx=i, fn=filename: 
                                          self.channel_widgets[idx]['file_var'].set(fn))
                    
                    # Determine start time
                    continue_from = action.get('continue_from')
                    if continue_from is not None and continue_from in channel_timestamps:
                        # Use timestamp from the channel we're continuing from
                        start_time = channel_timestamps[continue_from]
                        log(f"Ch{i} will continue from Ch{continue_from} at {start_time:.2f}s")
                    else:
                        # Use manual start time
                        start_time = action.get('start_time', 0.0)
                        if start_time > 0:
                            log(f"Ch{i} will start at {start_time:.2f}s")
                    
                    # Start at volume 0
                    if action['file_path']:
                        if self.channels[i].is_playing:
                            self.channels[i].stop()
                        
                        self.channels[i].play(start_time=start_time, initial_volume=0.0)
                    
                    fade_in_info.append({
                        'idx': i,
                        'target_vol': action['volume']
                    })
                    log(f"Will fade IN channel {i} to vol {action['volume']}")
            
            # Crossfade
            for step in range(steps + 1):
                progress = step / steps
                
                for info in fade_out_info:
                    vol = info['start_vol'] * (1 - progress)
                    self.channels[info['idx']].set_volume(vol)
                
                for info in fade_in_info:
                    vol = info['target_vol'] * progress
                    self.channels[info['idx']].set_volume(vol)
                
                time.sleep(step_time)
            
            # Finalize
            for info in fade_out_info:
                self.channels[info['idx']].stop()
                self.root.after(0, lambda idx=info['idx']: 
                              self.channel_widgets[idx]['play_var'].set("Play"))
            
            for info in fade_in_info:
                self.channels[info['idx']].set_volume(info['target_vol'])
                self.root.after(0, lambda idx=info['idx'], vol=info['target_vol']: 
                              self.channel_widgets[idx]['volume_var'].set(vol))
                self.root.after(0, lambda idx=info['idx']: 
                              self.channel_widgets[idx]['play_var'].set("Stop"))
            
            log(f"=== MACRO COMPLETE ===\n")
        
        threading.Thread(target=crossfade, daemon=True).start()
    
    def refresh_macro_buttons(self):
        for widget in self.macro_buttons_frame.winfo_children():
            widget.destroy()
        
        # If no macros, show placeholder
        if not self.macros:
            no_macros_label = ttk.Label(self.macro_buttons_frame, 
                                        text="No macros saved\nClick 'Save Current as Macro' to create one",
                                        font=('Consolas', 9),
                                        foreground='#6c7086')
            no_macros_label.pack(pady=20)
            return
        
        row = 0
        col = 0
        for name, macro in self.macros.items():
            if 'actions' in macro:
                play_chs = []
                stop_chs = []
                
                for a in macro['actions']:
                    if a['action'] == 'Play':
                        ch_str = str(a['channel_idx']+1)
                        
                        # Show continuation info
                        continue_from = a.get('continue_from')
                        if continue_from is not None:
                            ch_str += f"←{continue_from+1}"
                        elif a.get('start_time', 0) > 0:
                            ch_str += f"@{a['start_time']:.0f}s"
                        
                        play_chs.append(ch_str)
                    else:
                        stop_chs.append(str(a['channel_idx']+1))
                
                btn_text = f"{name}\n"
                if play_chs:
                    btn_text += f"▶ {','.join(play_chs)}"
                if stop_chs:
                    if play_chs:
                        btn_text += " "
                    btn_text += f"■ {','.join(stop_chs)}"
            else:
                btn_text = name
            
            btn = ttk.Button(self.macro_buttons_frame, text=btn_text, 
                           command=lambda n=name: self.apply_macro(n),
                           width=20)
            btn.grid(row=row, column=col, padx=5, pady=5, sticky=(tk.W, tk.E))
            col += 1
            if col > 2:
                col = 0
                row += 1
    
    def save_preset_file(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, 'w') as f:
                    json.dump(self.macros, f, indent=2)
                messagebox.showinfo("Success", "Preset saved!")
            except Exception as e:
                messagebox.showerror("Error", f"Could not save: {e}")
    
    def load_preset_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, 'r') as f:
                    self.macros = json.load(f)
                self.refresh_macro_buttons()
                messagebox.showinfo("Success", "Preset loaded!")
            except Exception as e:
                messagebox.showerror("Error", f"Could not load: {e}")

def main():
    root = tk.Tk()
    app = TTRPGMixer(root)
    root.mainloop()

if __name__ == "__main__":
    main()