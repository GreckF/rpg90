// Palette cycling. The texture is a "ramp" map: R = position along the
// cycled range (0 = first entry, 1 = last), so the same art works with any
// palette that defines the range. Each pixel shows palette entry
// cycle_start + (ramp position + offset) wrapped (or ping-ponged) inside the
// range - the classic way fire, lava and water were animated.
shader_type canvas_item;

uniform sampler2D palette_tex : filter_nearest, repeat_disable;
uniform int cycle_start = 240;
uniform int cycle_length = 16;
uniform float offset = 0.0;
// Ping-pong through the range instead of wrapping (smoother for fire).
uniform bool mirror = false;

void fragment() {
	vec4 t = texture(TEXTURE, UV);  // raw texel (COLOR would include modulate)
	if (t.a < 0.5) {
		discard;
	}
	int n = max(cycle_length, 1);
	int k = int(t.r * float(n - 1) + 0.5) + int(floor(offset));
	if (mirror && n > 1) {
		int m = 2 * (n - 1);
		k = ((k % m) + m) % m;
		if (k >= n) { k = m - k; }
	} else {
		k = ((k % n) + n) % n;
	}
	COLOR = vec4(texelFetch(palette_tex, ivec2(cycle_start + k, 0), 0).rgb, 1.0);
}
