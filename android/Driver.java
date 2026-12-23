package org.pipeknight.mobile;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.view.*;
import android.widget.*;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class Driver extends Activity implements SurfaceHolder.Callback {
    static { System.loadLibrary("driver"); }
    private static native String boot(int fd, String card, boolean vulkan, boolean racing);
    private static native void state(int mode);
    private static native void screen(Surface surface);
    private static native void input(int buttons, int steer, int left, int right, int brake, int gas);

    private static boolean matches(ByteBuffer elf) throws NoSuchAlgorithmException {
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        hash.update(elf);
        StringBuilder text = new StringBuilder();
        for (byte b : hash.digest()) text.append(String.format("%02x", b & 255));
        return BuildDisc.SHA.equals(text.toString());
    }

    private LinearLayout menu, controls;
    private TextView message;
    private CheckBox vulkan, racing;
    private boolean running, resumed, ready, ended, closing;
    private int keys, taps, hat, left, right, gas, brake, origin, stick = 128, steer = 128;
    private int wheelId = -1, gasId = -1, brakeId = -1;

    private void send() {
        input(keys | taps | hat, wheelId < 0 ? stick : steer, left, right, brake, gas);
    }
    private void releaseTouch() {
        wheelId = gasId = brakeId = -1;
        gas = brake = taps = 0;
        send();
    }
    private void update() {
        boolean active = ready && resumed && hasWindowFocus() && !closing;
        if (!active) {
            keys = hat = left = right = 0;
            stick = 128;
            releaseTouch();
        }
        state(closing ? 2 : active ? 1 : 0);
    }
    public void surfaceCreated(SurfaceHolder holder) { screen(holder.getSurface()); ready = true; update(); }
    public void surfaceChanged(SurfaceHolder holder, int format, int w, int h) { releaseTouch(); }
    public void surfaceDestroyed(SurfaceHolder holder) { ready = false; update(); screen(null); }
    public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); update(); }
    protected void onResume() { super.onResume(); resumed = true; update(); }
    protected void onPause() { resumed = false; update(); super.onPause(); }
    public void onBackPressed() {
        if (!running) { finish(); return; }
        closing = true;
        update();
    }
    protected void onDestroy() {
        // Back at the disc picker can leave this process alive for the next launch.
        // Only a booted guest needs the irreversible native stop request.
        closing = running;
        state(running ? 2 : 0);
        super.onDestroy();
        // The native runtime is one boot per process. Let the guest flush its card first.
        if (ended) android.os.Process.killProcess(android.os.Process.myPid());
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private static int axis(float value) { return Math.max(0, Math.min(255, Math.round(255 * value))); }
    private boolean touch(View view, MotionEvent e) {
        int action = e.getActionMasked();
        if (action == MotionEvent.ACTION_CANCEL) { releaseTouch(); return true; }
        for (int i = 0; i < e.getPointerCount(); i++) {
            if (action != MotionEvent.ACTION_MOVE && i != e.getActionIndex()) continue;
            int id = e.getPointerId(i);
            int x = (int)e.getX(i);
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) {
                if (id == wheelId) wheelId = -1;
                if (id == gasId) { gasId = -1; gas = 0; }
                if (id == brakeId) { brakeId = -1; brake = 0; }
                continue;
            }
            if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
                if (x < view.getWidth() / 2) {
                    if (wheelId < 0) { wheelId = id; origin = x; }
                } else if (x < view.getWidth() * 3 / 4) {
                    if (brakeId < 0) brakeId = id;
                } else if (gasId < 0) gasId = id;
            }
            if (id == wheelId) steer = axis(.5f + (x - origin) / (.36f * view.getWidth()));
            int pressure = axis((1 - e.getY(i) / view.getHeight()) / .7f);
            if (id == brakeId) brake = pressure;
            if (id == gasId) gas = pressure;
        }
        send();
        return true;
    }
    private TextView label(String text) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setGravity(Gravity.CENTER);
        t.setTextColor(Color.WHITE);
        t.setBackgroundColor(0x90091524);
        return t;
    }
    private void addControls(FrameLayout root) {
        controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.VERTICAL);
        LinearLayout row = new LinearLayout(this);
        String[] names = {"Left", "Up", "Down", "Right", "Circle", "Cross", "Start"};
        int[] bits = {128, 16, 64, 32, 8192, 16384, 8};
        for (int i = 0; i < names.length; i++) {
            int mask = bits[i];
            TextView key = label(names[i]);
            key.setOnTouchListener((v, e) -> {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN: taps |= mask; break;
                    case MotionEvent.ACTION_UP:
                    case MotionEvent.ACTION_CANCEL: taps &= ~mask; break;
                }
                send();
                return true;
            });
            row.addView(key, new LinearLayout.LayoutParams(0, dp(44), 1));
        }
        controls.addView(row);
        FrameLayout zones = new FrameLayout(this);
        zones.setOnTouchListener(this::touch);
        LinearLayout hints = new LinearLayout(this);
        for (String text : new String[]{"Drag to steer", "Brake ↑", "Gas ↑"})
            hints.addView(label(text), new LinearLayout.LayoutParams(0, dp(28), hints.getChildCount() == 0 ? 2 : 1));
        zones.addView(hints, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));
        controls.addView(zones, new LinearLayout.LayoutParams(-1, 0, 1));
        controls.setVisibility(View.GONE);
        root.addView(controls);
    }

    private void button(String text, View.OnClickListener action) {
        Button b = new Button(this);
        b.setText(text);
        b.setOnClickListener(action);
        menu.addView(b);
    }
    private CheckBox option(String text, boolean checked) {
        CheckBox b = new CheckBox(this);
        b.setText(text);
        b.setChecked(checked);
        return b;
    }
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(10, 18, 30));
        setContentView(root);
        SurfaceView panel = new SurfaceView(this);
        panel.getHolder().addCallback(this);
        panel.getHolder().setFixedSize(640, 480);
        android.util.DisplayMetrics m = getResources().getDisplayMetrics();
        int w = Math.min(m.widthPixels, m.heightPixels * 4 / 3);
        root.addView(panel, new FrameLayout.LayoutParams(w, w * 3 / 4, Gravity.CENTER));
        addControls(root);
        menu = new LinearLayout(this);
        menu.setOrientation(LinearLayout.VERTICAL);
        menu.setGravity(Gravity.CENTER);
        message = label(getTitle() + " · " + BuildDisc.MODE + "\n" +
                        BuildDisc.ID + " · 1.02 · Local PS2 ISO\nExperimental build. Slowdowns and audio gaps are expected.");
        message.setPadding(dp(12), dp(8), dp(12), dp(8));
        menu.addView(message);
        LinearLayout options = new LinearLayout(this);
        vulkan = option("Vulkan", true);
        racing = option("Racing triggers", false);
        options.addView(vulkan);
        options.addView(racing);
        menu.addView(options);
        button("Choose ISO", v -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 7));
        File dir = getExternalFilesDir(null);
        if (dir != null) {
            File disc = new File(dir, "Disc.iso");
            if (disc.isFile()) button("Play installed disc", v -> start(Uri.fromFile(disc)));
        }
        ScrollView scroll = new ScrollView(this);
        scroll.addView(menu);
        root.addView(scroll, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
    }
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == 7 && result == RESULT_OK && data != null && data.getData() != null) start(data.getData());
    }
    private void start(Uri uri) {
        if (running || ended) return;
        running = true;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        boolean gpu = vulkan.isChecked(), triggers = racing.isChecked();
        menu.setVisibility(View.GONE);
        controls.setVisibility(View.VISIBLE);
        new Thread(null, () -> {
            String reason;
            try (ParcelFileDescriptor file = getContentResolver().openFileDescriptor(uri, "r")) {
                if (file == null) throw new IOException();
                reason = boot(file.getFd(), new File(getFilesDir(), "card.ps2").getPath(), gpu, triggers);
            } catch (Exception e) {
                reason = "Could not read the ISO. Choose a local file.";
            }
            String result = reason;
            runOnUiThread(() -> {
                running = false;
                ended = true;
                if (isDestroyed()) { android.os.Process.killProcess(android.os.Process.myPid()); return; }
                if (closing) { finish(); return; }
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                controls.setVisibility(View.GONE);
                menu.removeAllViews();
                message.setText(result);
                menu.addView(message);
                button("Close", v -> finish());
                menu.setVisibility(View.VISIBLE);
            });
        }, "Guest", 16 * 1024 * 1024).start();
    }

    public boolean dispatchKeyEvent(KeyEvent e) {
        if (!running) return super.dispatchKeyEvent(e);
        int bit;
        switch (e.getKeyCode()) {
            case KeyEvent.KEYCODE_BUTTON_SELECT: bit = 1; break;
            case KeyEvent.KEYCODE_BUTTON_THUMBL: bit = 2; break;
            case KeyEvent.KEYCODE_BUTTON_THUMBR: bit = 4; break;
            case KeyEvent.KEYCODE_BUTTON_START: bit = 8; break;
            case KeyEvent.KEYCODE_DPAD_UP: bit = 16; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: bit = 32; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: bit = 64; break;
            case KeyEvent.KEYCODE_DPAD_LEFT: bit = 128; break;
            case KeyEvent.KEYCODE_BUTTON_L1: bit = 1024; break;
            case KeyEvent.KEYCODE_BUTTON_R1: bit = 2048; break;
            case KeyEvent.KEYCODE_BUTTON_Y: bit = 4096; break;
            case KeyEvent.KEYCODE_BUTTON_B: bit = 8192; break;
            case KeyEvent.KEYCODE_BUTTON_A: bit = 16384; break;
            case KeyEvent.KEYCODE_BUTTON_X: bit = 32768; break;
            case KeyEvent.KEYCODE_BUTTON_L2:
            case KeyEvent.KEYCODE_BUTTON_R2:
                boolean lt = e.getKeyCode() == KeyEvent.KEYCODE_BUTTON_L2;
                InputDevice device = e.getDevice();
                if (device != null && (device.getMotionRange(lt ? MotionEvent.AXIS_LTRIGGER : MotionEvent.AXIS_RTRIGGER) != null ||
                                       device.getMotionRange(lt ? MotionEvent.AXIS_BRAKE : MotionEvent.AXIS_GAS) != null)) return true;
                int value = e.getAction() == KeyEvent.ACTION_DOWN ? 255 : 0;
                if (lt) left = value; else right = value;
                send();
                return true;
            default: return super.dispatchKeyEvent(e);
        }
        if (e.getAction() == KeyEvent.ACTION_DOWN) keys |= bit; else keys &= ~bit;
        send();
        return true;
    }
    public boolean onGenericMotionEvent(MotionEvent e) {
        if (!running || !e.isFromSource(InputDevice.SOURCE_JOYSTICK)) return super.onGenericMotionEvent(e);
        stick = axis((1 + e.getAxisValue(MotionEvent.AXIS_X)) / 2);
        float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        hat = (x < -.5 ? 128 : x > .5 ? 32 : 0) | (y < -.5 ? 16 : y > .5 ? 64 : 0);
        InputDevice device = e.getDevice();
        if (device != null && (device.getMotionRange(MotionEvent.AXIS_LTRIGGER) != null || device.getMotionRange(MotionEvent.AXIS_BRAKE) != null))
            left = axis(Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)));
        if (device != null && (device.getMotionRange(MotionEvent.AXIS_RTRIGGER) != null || device.getMotionRange(MotionEvent.AXIS_GAS) != null))
            right = axis(Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)));
        send();
        return true;
    }
}
