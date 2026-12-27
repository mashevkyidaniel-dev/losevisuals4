# Создаёт проект мода Visuals (Fabric 1.21.11): прицел, клавиши, яркость.
import json, pathlib

def put(path, text):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.lstrip(), encoding="utf-8")

put("settings.gradle", """
pluginManagement {
    repositories {
        maven { url = 'https://maven.fabricmc.net/' }
        gradlePluginPortal()
    }
}
rootProject.name = 'visuals'
""")

put("build.gradle", """
plugins { id 'fabric-loom' version '1.14-SNAPSHOT' }
version = '1.6'
dependencies {
    minecraft 'com.mojang:minecraft:1.21.11'
    mappings loom.officialMojangMappings()
    modImplementation 'net.fabricmc:fabric-loader:0.18.2'
    modImplementation 'net.fabricmc.fabric-api:fabric-api:0.139.4+1.21.11'
}
tasks.withType(JavaCompile).configureEach { options.release = 21; options.encoding = 'UTF-8' }
""")

put("src/main/resources/fabric.mod.json", json.dumps({
    "schemaVersion": 1, "id": "visuals", "version": "1.6", "name": "Visuals",
    "environment": "client",
    "mixins": ["visuals.mixins.json"],
    "entrypoints": {"client": ["visuals.Visuals"]},
    "depends": {"minecraft": "1.21.11", "fabric-api": "*"}}, indent=2))

put("src/main/java/visuals/Visuals.java", """
package visuals;

import com.mojang.blaze3d.platform.InputConstants;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;
import java.util.function.Supplier;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.fabricmc.fabric.api.event.player.AttackEntityCallback;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.screens.PauseScreen;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.List;
import java.util.function.BooleanSupplier;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;

public class Visuals implements ClientModInitializer {
    static final int[] COLORS = {0xFF00FFAA, 0xFFFF0000, 0xFFFFFFFF, 0xFFFF55FF, 0xFFFFFF00, 0xFF55AAFF};
    static final String[] COLOR_NAMES = {"бирюзовый", "красный", "белый", "розовый", "жёлтый", "голубой"};

    static boolean cross = true, keys = true, bright = true;
    static int color = 0, size = 5, gap = 2;
    static boolean shiftWasDown = false;

    // Новые модули: состояния переключателей сохраняются в visuals.properties.
    static boolean hitboxCustomizer = false, targetEsp = false, tracerLines = false;
    static boolean elytraSwap = false, fastSwap = false, itemSwap = false;
    static boolean itemScroller = false, healingHelper = false;
    static boolean predictions = false, noFluidPredictions = false;

    public static final int[] SKY = {0, 0xFFFF77CC, 0xFF8844FF, 0xFFFF5533, 0xFF33DD99, 0xFF101030, 0xFF3399FF};
    static final String[] SKY_NAMES = {"обычное", "розовое", "фиолетовое", "закат", "мятное", "ночное", "синее"};
    public static int sky = 0, handX = 0, handY = 0, handSize = 10;
    static boolean info = true, items = true;
    static boolean timers = true, totems = true, safe = true, mark = true;
    public static int lockSlot = 0;
    static boolean circles = true, trail = false, scope = true;
    static int hitFx = 1;
    static final String[] FX_NAMES = {"выкл", "искры", "кубы", "ромбы", "пузыри"};
    static boolean wasOnGround = true;
    static boolean death = true, states = true, streamer = false;
    static boolean wasDead = false;
    static int[] deathPos = null;
    static boolean zoom = true, pickup = true;
    static int savedFov = 0;
    static Map<String, Integer> lastCounts = null;
    static final List<String> LOG = new java.util.ArrayList<>();
    static int logTicks = 0;
    static int combatTicks = 0;
    static final Map<String, Integer> POPS = new LinkedHashMap<>();

    public static void totemPop(String name) {
        POPS.merge(name, 1, Integer::sum);
    }

    static Path file() {
        return FabricLoader.getInstance().getConfigDir().resolve("visuals.properties");
    }

    static void load() {
        Properties p = new Properties();
        try (var in = Files.newInputStream(file())) {
            p.load(in);
            cross = Boolean.parseBoolean(p.getProperty("cross", "true"));
            keys = Boolean.parseBoolean(p.getProperty("keys", "true"));
            bright = Boolean.parseBoolean(p.getProperty("bright", "true"));
            color = Math.floorMod(Integer.parseInt(p.getProperty("color", "0")), COLORS.length);
            size = Integer.parseInt(p.getProperty("size", "5"));
            gap = Integer.parseInt(p.getProperty("gap", "2"));
            sky = Math.floorMod(Integer.parseInt(p.getProperty("sky", "0")), SKY.length);
            handX = Integer.parseInt(p.getProperty("handX", "0"));
            handY = Integer.parseInt(p.getProperty("handY", "0"));
            handSize = Integer.parseInt(p.getProperty("handSize", "10"));
            info = Boolean.parseBoolean(p.getProperty("info", "true"));
            items = Boolean.parseBoolean(p.getProperty("items", "true"));
            timers = Boolean.parseBoolean(p.getProperty("timers", "true"));
            totems = Boolean.parseBoolean(p.getProperty("totems", "true"));
            safe = Boolean.parseBoolean(p.getProperty("safe", "true"));
            mark = Boolean.parseBoolean(p.getProperty("mark", "true"));
            lockSlot = Integer.parseInt(p.getProperty("lockSlot", "0"));
            circles = Boolean.parseBoolean(p.getProperty("circles", "true"));
            trail = Boolean.parseBoolean(p.getProperty("trail", "false"));
            scope = Boolean.parseBoolean(p.getProperty("scope", "true"));
            death = Boolean.parseBoolean(p.getProperty("death", "true"));
            states = Boolean.parseBoolean(p.getProperty("states", "true"));
            streamer = Boolean.parseBoolean(p.getProperty("streamer", "false"));
            zoom = Boolean.parseBoolean(p.getProperty("zoom", "true"));
            pickup = Boolean.parseBoolean(p.getProperty("pickup", "true"));
            hitFx = Math.floorMod(Integer.parseInt(p.getProperty("hitFx", "1")), FX_NAMES.length);
            hitboxCustomizer = Boolean.parseBoolean(p.getProperty("hitboxCustomizer", "false"));
            targetEsp = Boolean.parseBoolean(p.getProperty("targetEsp", "false"));
            tracerLines = Boolean.parseBoolean(p.getProperty("tracerLines", "false"));
            elytraSwap = Boolean.parseBoolean(p.getProperty("elytraSwap", "false"));
            fastSwap = Boolean.parseBoolean(p.getProperty("fastSwap", "false"));
            itemSwap = Boolean.parseBoolean(p.getProperty("itemSwap", "false"));
            itemScroller = Boolean.parseBoolean(p.getProperty("itemScroller", "false"));
            healingHelper = Boolean.parseBoolean(p.getProperty("healingHelper", "false"));
            predictions = Boolean.parseBoolean(p.getProperty("predictions", "false"));
            noFluidPredictions = Boolean.parseBoolean(p.getProperty("noFluidPredictions", "false"));
        } catch (IOException | NumberFormatException ignored) {
        }
    }

    static void save() {
        Properties p = new Properties();
        p.setProperty("cross", String.valueOf(cross));
        p.setProperty("keys", String.valueOf(keys));
        p.setProperty("bright", String.valueOf(bright));
        p.setProperty("color", String.valueOf(color));
        p.setProperty("size", String.valueOf(size));
        p.setProperty("gap", String.valueOf(gap));
        p.setProperty("sky", String.valueOf(sky));
        p.setProperty("handX", String.valueOf(handX));
        p.setProperty("handY", String.valueOf(handY));
        p.setProperty("handSize", String.valueOf(handSize));
        p.setProperty("info", String.valueOf(info));
        p.setProperty("items", String.valueOf(items));
        p.setProperty("timers", String.valueOf(timers));
        p.setProperty("totems", String.valueOf(totems));
        p.setProperty("safe", String.valueOf(safe));
        p.setProperty("mark", String.valueOf(mark));
        p.setProperty("lockSlot", String.valueOf(lockSlot));
        p.setProperty("circles", String.valueOf(circles));
        p.setProperty("trail", String.valueOf(trail));
        p.setProperty("scope", String.valueOf(scope));
        p.setProperty("death", String.valueOf(death));
        p.setProperty("states", String.valueOf(states));
        p.setProperty("streamer", String.valueOf(streamer));
        p.setProperty("zoom", String.valueOf(zoom));
        p.setProperty("pickup", String.valueOf(pickup));
        p.setProperty("hitFx", String.valueOf(hitFx));
        p.setProperty("hitboxCustomizer", String.valueOf(hitboxCustomizer));
        p.setProperty("targetEsp", String.valueOf(targetEsp));
        p.setProperty("tracerLines", String.valueOf(tracerLines));
        p.setProperty("elytraSwap", String.valueOf(elytraSwap));
        p.setProperty("fastSwap", String.valueOf(fastSwap));
        p.setProperty("itemSwap", String.valueOf(itemSwap));
        p.setProperty("itemScroller", String.valueOf(itemScroller));
        p.setProperty("healingHelper", String.valueOf(healingHelper));
        p.setProperty("predictions", String.valueOf(predictions));
        p.setProperty("noFluidPredictions", String.valueOf(noFluidPredictions));
        try (var out = Files.newOutputStream(file())) {
            p.store(out, "Visuals");
        } catch (IOException ignored) {
        }
    }

    @Override
    public void onInitializeClient() {
        load();
        HudElementRegistry.replaceElement(VanillaHudElements.CROSSHAIR, old -> (g, delta) -> {
            if (cross) crosshair(g);
            else old.render(g, delta);
        });
        HudElementRegistry.addLast(Identifier.fromNamespaceAndPath("visuals", "keys"), (g, delta) -> {
            if (keys) drawKeys(g);
        });
        HudElementRegistry.addLast(Identifier.fromNamespaceAndPath("visuals", "info"), (g, delta) -> {
            if (info) drawInfo(g);
            if (items) drawItems(g);
            drawExtra(g);
        });
        AttackEntityCallback.EVENT.register((player, level, hand, entity, hit) -> {
            if (level.isClientSide()) hitEffect(entity);
            return InteractionResult.PASS;
        });
        ClientTickEvents.END_CLIENT_TICK.register(Visuals::tick);
    }

    static void tick(Minecraft mc) {
        boolean down = InputConstants.isKeyDown(mc.getWindow(), InputConstants.KEY_RSHIFT);
        if (down && !shiftWasDown && mc.screen == null && mc.player != null) mc.setScreen(new Menu());
        shiftWasDown = down;

        boolean zooming = zoom && mc.player != null && mc.screen == null
                && InputConstants.isKeyDown(mc.getWindow(), InputConstants.KEY_C);
        if (zooming && savedFov == 0) {
            savedFov = mc.options.fov().get();
            mc.options.fov().set(30);
        } else if (!zooming && savedFov != 0) {
            mc.options.fov().set(savedFov);
            savedFov = 0;
        }
        if (mc.level == null) {
            lastCounts = null;
            LOG.clear();
            POPS.clear();
            combatTicks = 0;
            deathPos = null;
        }
        if (mc.player == null) return;
        if (mc.player.hurtTime > 0) combatTicks = 300;
        else if (combatTicks > 0) combatTicks--;
        if (mc.screen instanceof PauseScreen) {
            String quit = Component.translatable("menu.disconnect").getString();
            for (var child : mc.screen.children()) {
                if (child instanceof AbstractWidget w && w.getMessage().getString().equals(quit)) {
                    w.active = !(safe && combatTicks > 0);
                }
            }
        }
        worldEffects(mc);
        trackPickups(mc);
        boolean dead = mc.player.isDeadOrDying();
        if (dead && !wasDead) {
            deathPos = new int[] {mc.player.getBlockX(), mc.player.getBlockY(), mc.player.getBlockZ()};
        }
        wasDead = dead;
        var effect = mc.player.getEffect(MobEffects.NIGHT_VISION);
        if (bright && effect == null) {
            mc.player.addEffect(new MobEffectInstance(MobEffects.NIGHT_VISION, -1, 0, false, false, false));
        } else if (!bright && effect != null && effect.isInfiniteDuration()) {
            mc.player.removeEffect(MobEffects.NIGHT_VISION);
        }
    }

    static void crosshair(GuiGraphics g) {
        if (!Minecraft.getInstance().options.getCameraType().isFirstPerson()) return;
        int x = g.guiWidth() / 2, y = g.guiHeight() / 2, a = gap, b = gap + size, c = COLORS[color];
        g.fill(x - b, y, x - a, y + 1, c);
        g.fill(x + a + 1, y, x + b + 1, y + 1, c);
        g.fill(x, y - b, x + 1, y - a, c);
        g.fill(x, y + a + 1, x + 1, y + b + 1, c);
    }

    static void drawKeys(GuiGraphics g) {
        var o = Minecraft.getInstance().options;
        key(g, "W", o.keyUp, 28, 6, 20);
        key(g, "A", o.keyLeft, 6, 28, 20);
        key(g, "S", o.keyDown, 28, 28, 20);
        key(g, "D", o.keyRight, 50, 28, 20);
        key(g, "LMB", o.keyAttack, 6, 50, 31);
        key(g, "RMB", o.keyUse, 39, 50, 31);
        key(g, "SPACE", o.keyJump, 6, 72, 64);
    }

    static void key(GuiGraphics g, String name, KeyMapping k, int x, int y, int w) {
        boolean down = k.isDown();
        g.fill(x, y, x + w, y + 20, down ? 0xC0FFFFFF : 0x80000000);
        g.drawCenteredString(Minecraft.getInstance().font, name, x + w / 2, y + 6, down ? 0xFF000000 : 0xFFFFFFFF);
    }

    static void drawInfo(GuiGraphics g) {
        var mc = Minecraft.getInstance();
        if (mc.player == null) return;
        var net = mc.getConnection();
        var me = net == null ? null : net.getPlayerInfo(mc.player.getUUID());
        String[] lines = {
            "FPS: " + mc.getFps(),
            streamer ? "XYZ: скрыто" : "XYZ: " + mc.player.getBlockX() + " " + mc.player.getBlockY() + " " + mc.player.getBlockZ(),
            "Пинг: " + (me == null ? 0 : me.getLatency()) + " мс"
        };
        for (int i = 0; i < lines.length; i++) {
            g.drawString(mc.font, lines[i], 6, 98 + i * 11, 0xFFFFFFFF);
        }
    }

    static void drawItems(GuiGraphics g) {
        var mc = Minecraft.getInstance();
        if (mc.player == null) return;
        EquipmentSlot[] slots = {EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS,
            EquipmentSlot.FEET, EquipmentSlot.MAINHAND, EquipmentSlot.OFFHAND};
        int x = g.guiWidth() - 22, y = g.guiHeight() / 2 - 60;
        for (EquipmentSlot slot : slots) {
            ItemStack stack = mc.player.getItemBySlot(slot);
            if (!stack.isEmpty()) {
                g.renderItem(stack, x, y);
                g.renderItemDecorations(mc.font, stack, x, y);
                if (stack.isDamageableItem()) {
                    String left = String.valueOf(stack.getMaxDamage() - stack.getDamageValue());
                    g.drawString(mc.font, left, x - mc.font.width(left) - 4, y + 4, 0xFFFFFFFF);
                }
            }
            y += 20;
        }
    }

    static void worldEffects(Minecraft mc) {
        if (mc.level == null || mc.isPaused()) return;
        var p = mc.player;
        boolean ground = p.onGround();
        if (circles && wasOnGround && !ground && p.getDeltaMovement().y > 0) {
            for (int i = 0; i < 32; i++) {
                double a = Math.PI * 2 * i / 32;
                mc.level.addParticle(ParticleTypes.END_ROD, p.getX() + Math.cos(a) * 0.8, p.getY() + 0.05,
                        p.getZ() + Math.sin(a) * 0.8, 0, 0, 0);
            }
        }
        wasOnGround = ground;
        var v = p.getDeltaMovement();
        if (trail && v.x * v.x + v.z * v.z > 0.005) {
            mc.level.addParticle(ParticleTypes.END_ROD, p.getX(), p.getY() + 0.1, p.getZ(), 0, 0, 0);
        }
    }

    static void hitEffect(Entity target) {
        var level = Minecraft.getInstance().level;
        if (level == null || hitFx == 0) return;
        double x = target.getX(), y = target.getY() + target.getBbHeight() / 2, z = target.getZ();
        if (hitFx == 1 || hitFx == 4) {
            var type = hitFx == 1 ? ParticleTypes.ELECTRIC_SPARK : ParticleTypes.BUBBLE_POP;
            for (int i = 0; i < 20; i++) {
                level.addParticle(type, x + Math.random() - 0.5, y + Math.random() - 0.5, z + Math.random() - 0.5, 0, 0, 0);
            }
            return;
        }
        double r = 0.6;
        double[][] points = hitFx == 2
                ? new double[][] {{-r,-r,-r}, {r,-r,-r}, {r,-r,r}, {-r,-r,r}, {-r,r,-r}, {r,r,-r}, {r,r,r}, {-r,r,r}}
                : new double[][] {{r,0,0}, {0,0,r}, {-r,0,0}, {0,0,-r}, {0,r,0}, {0,-r,0}};
        int[][] edges = hitFx == 2
                ? new int[][] {{0,1}, {1,2}, {2,3}, {3,0}, {4,5}, {5,6}, {6,7}, {7,4}, {0,4}, {1,5}, {2,6}, {3,7}}
                : new int[][] {{0,1}, {1,2}, {2,3}, {3,0}, {4,0}, {4,1}, {4,2}, {4,3}, {5,0}, {5,1}, {5,2}, {5,3}};
        for (int[] e : edges) {
            double[] a = points[e[0]], b = points[e[1]];
            for (int i = 0; i <= 6; i++) {
                double t = i / 6.0;
                level.addParticle(ParticleTypes.END_ROD, x + a[0] + (b[0] - a[0]) * t,
                        y + a[1] + (b[1] - a[1]) * t, z + a[2] + (b[2] - a[2]) * t, 0, 0, 0);
            }
        }
    }

    static void trackPickups(Minecraft mc) {
        if (logTicks > 0 && --logTicks == 0) LOG.clear();
        Map<String, Integer> now = new LinkedHashMap<>();
        var inv = mc.player.getInventory();
        for (int i = 0; i < inv.getContainerSize(); i++) {
            ItemStack stack = inv.getItem(i);
            if (!stack.isEmpty()) now.merge(stack.getHoverName().getString(), stack.getCount(), Integer::sum);
        }
        if (pickup && lastCounts != null && mc.screen == null) {
            for (var e : now.entrySet()) {
                int added = e.getValue() - lastCounts.getOrDefault(e.getKey(), 0);
                if (added > 0) {
                    LOG.add("+" + added + " " + e.getKey());
                    if (LOG.size() > 5) LOG.remove(0);
                    logTicks = 100;
                }
            }
        }
        lastCounts = now;
    }

    static void drawExtra(GuiGraphics g) {
        var mc = Minecraft.getInstance();
        if (mc.player == null) return;
        int y = 135;
        if (pickup) {
            for (int i = 0; i < LOG.size(); i++) {
                String line = LOG.get(i);
                g.drawString(mc.font, line, g.guiWidth() - mc.font.width(line) - 6, 6 + i * 11, 0xFFAAFFAA);
            }
        }
        var used = mc.player.getUseItem();
        if (scope && mc.player.isUsingItem() && mc.options.getCameraType().isFirstPerson()
                && (used.is(Items.BOW) || used.is(Items.CROSSBOW) || used.is(Items.TRIDENT))) {
            int cx = g.guiWidth() / 2, cy = g.guiHeight() / 2;
            g.fill(cx - 40, cy, cx - 12, cy + 1, COLORS[color]);
            g.fill(cx + 13, cy, cx + 41, cy + 1, COLORS[color]);
            g.fill(cx, cy + 12, cx + 1, cy + 40, COLORS[color]);
        }
        if (death && !streamer && deathPos != null) {
            g.drawString(mc.font, "Смерть: " + deathPos[0] + " " + deathPos[1] + " " + deathPos[2], 6, y, 0xFFFF7777);
            y += 11;
        }
        if (states) {
            String state = mc.player.isShiftKeyDown() ? "Крадёшься" : mc.player.isSprinting() ? "Бежишь" : "";
            if (!state.isEmpty()) {
                g.drawString(mc.font, state, 6, y, 0xFF88CCFF);
                y += 11;
            }
        }
        if (timers) {
            for (var e : mc.player.getActiveEffects()) {
                if (e.isInfiniteDuration()) continue;
                int sec = e.getDuration() / 20;
                String text = e.getEffect().value().getDisplayName().getString() + " " + sec / 60 + ":" + (sec % 60 < 10 ? "0" : "") + sec % 60;
                g.drawString(mc.font, text, 6, y, 0xFF88FF88);
                y += 11;
            }
        }
        if (totems) {
            for (var pop : POPS.entrySet()) {
                g.drawString(mc.font, "Тотемы " + pop.getKey() + ": " + pop.getValue(), 6, y, 0xFFFFDD55);
                y += 11;
            }
        }
        var inv = mc.player.getInventory();
        for (int i = 0; i < 9; i++) {
            ItemStack stack = inv.getItem(i);
            int x = g.guiWidth() / 2 - 88 + i * 20, sy = g.guiHeight() - 19;
            if (mark && (stack.is(Items.TOTEM_OF_UNDYING) || stack.is(Items.GOLDEN_APPLE)
                    || stack.is(Items.ENCHANTED_GOLDEN_APPLE) || stack.is(Items.ENDER_PEARL))) {
                frame(g, x, sy, 0xFF55FF55);
            }
            if (lockSlot == i + 1) frame(g, x, sy, 0xFFFF5555);
            float cd = mc.player.getCooldowns().getCooldownPercent(stack, 0f);
            if (timers && cd > 0) {
                g.drawCenteredString(mc.font, (int) Math.ceil(cd * 100) + "%", x + 8, sy - 14, 0xFFFFFFFF);
            }
        }
    }

    static void frame(GuiGraphics g, int x, int y, int c) {
        g.fill(x - 1, y - 1, x + 17, y, c);
        g.fill(x - 1, y + 16, x + 17, y + 17, c);
        g.fill(x - 1, y, x, y + 16, c);
        g.fill(x + 16, y, x + 17, y + 16, c);
    }

    static int next(int v, int min, int max) {
        return v >= max ? min : v + 1;
    }

    static String onOff(boolean v) {
        return v ? "вкл" : "выкл";
    }

    record Opt(String name, BooleanSupplier on, Supplier<String> value, Runnable action) {
    }

    static Opt flag(String name, BooleanSupplier on, Runnable action) {
        return new Opt(name, on, null, action);
    }

    static Opt pick(String name, Supplier<String> value, Runnable action) {
        return new Opt(name, null, value, action);
    }

    static class Menu extends Screen {
        static final String[] TABS = {"Прицел", "Экран", "Мир", "PvP", "Swap"};
        static final int ACCENT = 0xFF19D3AE, W = 388, H = 220;
        static int tab = 0;

        Menu() {
            super(Component.literal("Lose Visuals"));
        }

        static List<Opt> options() {
            if (tab == 0) return List.of(
                flag("Прицел", () -> cross, () -> cross = !cross),
                pick("Цвет", () -> COLOR_NAMES[color], () -> color = (color + 1) % COLORS.length),
                pick("Длина", () -> String.valueOf(size), () -> size = next(size, 2, 12)),
                pick("Отступ", () -> String.valueOf(gap), () -> gap = next(gap, 0, 6)),
                flag("Дальний прицел", () -> scope, () -> scope = !scope));
            if (tab == 1) return List.of(
                flag("Клавиши", () -> keys, () -> keys = !keys),
                flag("FPS, XYZ, пинг", () -> info, () -> info = !info),
                flag("Броня", () -> items, () -> items = !items),
                flag("Таймеры", () -> timers, () -> timers = !timers),
                flag("Тотемы", () -> totems, () -> totems = !totems),
                flag("Подсветка", () -> mark, () -> mark = !mark),
                flag("Метка смерти", () -> death, () -> death = !death),
                flag("Состояния", () -> states, () -> states = !states));
            if (tab == 3) return List.of(
                flag("Hitbox Customizer", () -> hitboxCustomizer, () -> hitboxCustomizer = !hitboxCustomizer),
                flag("Target ESP", () -> targetEsp, () -> targetEsp = !targetEsp),
                flag("Tracer Lines", () -> tracerLines, () -> tracerLines = !tracerLines),
                flag("Predictions", () -> predictions, () -> predictions = !predictions),
                flag("No Fluid Predictions", () -> noFluidPredictions, () -> noFluidPredictions = !noFluidPredictions));
            if (tab == 4) return List.of(
                flag("Elytra Swap", () -> elytraSwap, () -> elytraSwap = !elytraSwap),
                flag("Fast Swap", () -> fastSwap, () -> fastSwap = !fastSwap),
                flag("Item Swap", () -> itemSwap, () -> itemSwap = !itemSwap),
                flag("Item Scroller", () -> itemScroller, () -> itemScroller = !itemScroller),
                flag("Healing Helper", () -> healingHelper, () -> healingHelper = !healingHelper),
                flag("Zoom (клавиша C)", () -> zoom, () -> zoom = !zoom),
                flag("Лог предметов", () -> pickup, () -> pickup = !pickup),
                flag("PvP-сейв", () -> safe, () -> safe = !safe),
                pick("Замок слота", () -> lockSlot == 0 ? "выкл" : String.valueOf(lockSlot), () -> lockSlot = next(lockSlot, 0, 9)),
                flag("Стример-режим", () -> streamer, () -> streamer = !streamer));
            if (tab == 2) return List.of(
                flag("Яркость", () -> bright, () -> bright = !bright),
                pick("Небо", () -> SKY_NAMES[sky], () -> sky = (sky + 1) % SKY.length),
                pick("Рука вбок", () -> String.valueOf(handX), () -> handX = next(handX, -5, 5)),
                pick("Рука вверх", () -> String.valueOf(handY), () -> handY = next(handY, -5, 5)),
                pick("Размер руки", () -> handSize * 10 + "%", () -> handSize = next(handSize, 5, 15)),
                flag("Круги прыжка", () -> circles, () -> circles = !circles),
                flag("След", () -> trail, () -> trail = !trail),
                pick("Удар", () -> FX_NAMES[hitFx], () -> hitFx = (hitFx + 1) % FX_NAMES.length));
            return List.of(
                flag("PvP-сейв", () -> safe, () -> safe = !safe),
                pick("Замок слота", () -> lockSlot == 0 ? "выкл" : String.valueOf(lockSlot), () -> lockSlot = next(lockSlot, 0, 9)),
                flag("Стример-режим", () -> streamer, () -> streamer = !streamer));
        }

        int left() {
            return (width - W) / 2;
        }

        int top() {
            return (height - H) / 2;
        }

        static void round(GuiGraphics g, int x, int y, int w, int h, int c) {
            g.fill(x + 2, y, x + w - 2, y + 1, c);
            g.fill(x + 1, y + 1, x + w - 1, y + 2, c);
            g.fill(x, y + 2, x + w, y + h - 2, c);
            g.fill(x + 1, y + h - 2, x + w - 1, y + h - 1, c);
            g.fill(x + 2, y + h - 1, x + w - 2, y + h, c);
        }

        static boolean inside(double mx, double my, int x, int y, int w, int h) {
            return mx >= x && mx < x + w && my >= y && my < y + h;
        }

        @Override
        public void render(GuiGraphics g, int mouseX, int mouseY, float delta) {
            super.render(g, mouseX, mouseY, delta);
            int x = left(), y = top();
            round(g, x, y, W, H, 0xF0101418);
            g.drawString(font, "LOSE VISUALS", x + 12, y + 12, ACCENT);
            g.fill(x + 10, y + 28, x + W - 10, y + 29, 0xFF252C33);
            for (int i = 0; i < TABS.length; i++) {
                int ty = y + 36 + i * 24;
                boolean hover = inside(mouseX, mouseY, x + 8, ty, 82, 20);
                if (i == tab || hover) round(g, x + 8, ty, 82, 20, i == tab ? 0xFF17332F : 0xFF1A2026);
                if (i == tab) g.fill(x + 8, ty + 4, x + 10, ty + 16, ACCENT);
                g.drawString(font, TABS[i], x + 18, ty + 6, i == tab ? 0xFFFFFFFF : 0xFF8B949E);
            }
            List<Opt> list = options();
            for (int i = 0; i < list.size(); i++) {
                Opt o = list.get(i);
                int cx = x + 98 + (i % 2) * 142, cy = y + 36 + (i / 2) * 34;
                round(g, cx, cy, 138, 30, inside(mouseX, mouseY, cx, cy, 138, 30) ? 0xFF232B33 : 0xFF1A2026);
                g.drawString(font, o.name(), cx + 8, cy + (o.value() == null ? 11 : 5), 0xFFE6EDF3);
                if (o.value() != null) {
                    g.drawString(font, o.value().get(), cx + 8, cy + 17, ACCENT);
                } else {
                    boolean on = o.on().getAsBoolean();
                    round(g, cx + 110, cy + 9, 22, 12, on ? ACCENT : 0xFF39424C);
                    round(g, cx + (on ? 121 : 111), cy + 10, 10, 10, 0xFFFFFFFF);
                }
            }
        }

        @Override
        public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
            double mx = event.x(), my = event.y();
            int x = left(), y = top();
            for (int i = 0; i < TABS.length; i++) {
                if (inside(mx, my, x + 8, y + 36 + i * 24, 82, 20)) {
                    tab = i;
                    return true;
                }
            }
            List<Opt> list = options();
            for (int i = 0; i < list.size(); i++) {
                if (inside(mx, my, x + 98 + (i % 2) * 142, y + 36 + (i / 2) * 34, 138, 30)) {
                    list.get(i).action().run();
                    save();
                    return true;
                }
            }
            return super.mouseClicked(event, doubleClick);
        }

        @Override
        public boolean keyPressed(KeyEvent event) {
            if (event.key() == InputConstants.KEY_RSHIFT) {
                shiftWasDown = true;
                onClose();
                return true;
            }
            return super.keyPressed(event);
        }

        @Override
        public boolean isPauseScreen() {
            return false;
        }
    }
}
""")
put("src/main/java/visuals/mixin/SkyMixin.java", """
package visuals.mixin;

import net.minecraft.world.attribute.EnvironmentAttribute;
import net.minecraft.world.attribute.EnvironmentAttributeProbe;
import net.minecraft.world.attribute.EnvironmentAttributes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import visuals.Visuals;

@Mixin(EnvironmentAttributeProbe.class)
public class SkyMixin {
    @Inject(method = "getValue", at = @At("RETURN"), cancellable = true)
    private void visuals$sky(EnvironmentAttribute<?> attribute, float partialTick, CallbackInfoReturnable<Object> cir) {
        if (Visuals.sky != 0 && attribute == EnvironmentAttributes.SKY_COLOR) {
            cir.setReturnValue(Visuals.SKY[Visuals.sky]);
        }
    }
}
""")
put("src/main/java/visuals/mixin/HandMixin.java", """
package visuals.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.client.renderer.ItemInHandRenderer;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import visuals.Visuals;

@Mixin(ItemInHandRenderer.class)
public class HandMixin {
    @Inject(method = "renderArmWithItem", at = @At(value = "INVOKE",
            target = "Lcom/mojang/blaze3d/vertex/PoseStack;pushPose()V", ordinal = 0, shift = At.Shift.AFTER))
    private void visuals$hand(AbstractClientPlayer player, float partialTick, float pitch, InteractionHand hand,
            float swing, ItemStack stack, float equip, PoseStack pose, SubmitNodeCollector collector, int light,
            CallbackInfo ci) {
        HumanoidArm arm = hand == InteractionHand.MAIN_HAND ? player.getMainArm() : player.getMainArm().getOpposite();
        float side = arm == HumanoidArm.RIGHT ? 1f : -1f;
        float px = side * 0.56f, py = -0.52f, pz = -0.72f;
        float s = Visuals.handSize / 10f;
        pose.translate(side * Visuals.handX * 0.08f, Visuals.handY * 0.08f, 0f);
        pose.translate(px, py, pz);
        pose.scale(s, s, s);
        pose.translate(-px, -py, -pz);
    }
}
""")
put("src/main/java/visuals/mixin/TotemMixin.java", """
package visuals.mixin;

import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientPacketListener;
import net.minecraft.network.protocol.game.ClientboundEntityEventPacket;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import visuals.Visuals;

@Mixin(ClientPacketListener.class)
public class TotemMixin {
    @Inject(method = "handleEntityEvent", at = @At("TAIL"))
    private void visuals$totem(ClientboundEntityEventPacket packet, CallbackInfo ci) {
        var mc = Minecraft.getInstance();
        if (packet.getEventId() == 35 && mc.level != null
                && packet.getEntity(mc.level) instanceof Player p && p != mc.player) {
            Visuals.totemPop(p.getName().getString());
        }
    }
}
""")
put("src/main/java/visuals/mixin/LockMixin.java", """
package visuals.mixin;

import net.minecraft.client.player.LocalPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import visuals.Visuals;

@Mixin(LocalPlayer.class)
public class LockMixin {
    @Inject(method = "drop", at = @At("HEAD"), cancellable = true)
    private void visuals$lock(boolean fullStack, CallbackInfoReturnable<Boolean> cir) {
        LocalPlayer self = (LocalPlayer) (Object) this;
        if (Visuals.lockSlot == self.getInventory().getSelectedSlot() + 1) {
            cir.setReturnValue(false);
        }
    }
}
""")
put("src/main/resources/visuals.mixins.json", json.dumps({
    "required": True, "package": "visuals.mixin", "compatibilityLevel": "JAVA_21",
    "client": ["SkyMixin", "HandMixin", "TotemMixin", "LockMixin"], "injectors": {"defaultRequire": 0}}, indent=2))


# Звуки удара
import base64
for name, data in {'assets/minecraft/sounds/custom/strong.ogg': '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', 'assets/minecraft/sounds/custom/crit.ogg': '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', 'assets/minecraft/sounds/custom/knockback.ogg': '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', 'assets/minecraft/sounds/custom/sweep.ogg': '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', 'assets/minecraft/sounds/custom/weak.ogg': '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', 'assets/minecraft/sounds/custom/nodamage.ogg': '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', 'assets/minecraft/sounds.json': 'ewogImVudGl0eS5wbGF5ZXIuYXR0YWNrLnN0cm9uZyI6IHsKICAicmVwbGFjZSI6IHRydWUsCiAgInNvdW5kcyI6IFsKICAgImN1c3RvbS9zdHJvbmciCiAgXQogfSwKICJlbnRpdHkucGxheWVyLmF0dGFjay5jcml0IjogewogICJyZXBsYWNlIjogdHJ1ZSwKICAic291bmRzIjogWwogICAiY3VzdG9tL2NyaXQiCiAgXQogfSwKICJlbnRpdHkucGxheWVyLmF0dGFjay5rbm9ja2JhY2siOiB7CiAgInJlcGxhY2UiOiB0cnVlLAogICJzb3VuZHMiOiBbCiAgICJjdXN0b20va25vY2tiYWNrIgogIF0KIH0sCiAiZW50aXR5LnBsYXllci5hdHRhY2suc3dlZXAiOiB7CiAgInJlcGxhY2UiOiB0cnVlLAogICJzb3VuZHMiOiBbCiAgICJjdXN0b20vc3dlZXAiCiAgXQogfSwKICJlbnRpdHkucGxheWVyLmF0dGFjay53ZWFrIjogewogICJyZXBsYWNlIjogdHJ1ZSwKICAic291bmRzIjogWwogICAiY3VzdG9tL3dlYWsiCiAgXQogfSwKICJlbnRpdHkucGxheWVyLmF0dGFjay5ub2RhbWFnZSI6IHsKICAicmVwbGFjZSI6IHRydWUsCiAgInNvdW5kcyI6IFsKICAgImN1c3RvbS9ub2RhbWFnZSIKICBdCiB9Cn0='}.items():
    p = pathlib.Path('src/main/resources') / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(base64.b64decode(data))

print("Проект создан")
