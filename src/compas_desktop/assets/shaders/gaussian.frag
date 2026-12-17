#version 330 core
in vec2 gaussian_position;
flat in vec4 gaussian_color;
out vec4 fragment_color;

void main() {
    float radius_squared = dot(gaussian_position, gaussian_position);
    float alpha = gaussian_color.a * exp(-0.5 * radius_squared);
    if (radius_squared > 9.0 || alpha < 1.0 / 255.0) discard;
    fragment_color = vec4(gaussian_color.rgb, alpha);
}
