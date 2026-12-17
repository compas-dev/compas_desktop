#version 330 core
layout(points) in;
layout(triangle_strip, max_vertices = 4) out;

in vec2 basis_x[];
in vec2 basis_y[];
in vec4 splat_color[];

out vec2 gaussian_position;
flat out vec4 gaussian_color;

uniform float opacity;

void corner(vec2 point) {
    gaussian_position = point;
    gaussian_color = vec4(splat_color[0].rgb, splat_color[0].a * opacity);
    gl_Position = gl_in[0].gl_Position;
    gl_Position.xy += gl_Position.w * (basis_x[0] * point.x + basis_y[0] * point.y);
    EmitVertex();
}

void main() {
    float alpha = splat_color[0].a * opacity;
    if (alpha < 1.0 / 255.0) return;
    float radius = sqrt(min(9.0, 2.0 * log(255.0 * alpha)));
    corner(vec2(-radius, -radius));
    corner(vec2( radius, -radius));
    corner(vec2(-radius,  radius));
    corner(vec2( radius,  radius));
    EndPrimitive();
}
