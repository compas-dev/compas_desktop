#version 330 core
in vec3 edge_color;
out vec4 fragment_color;
uniform bool selected;
uniform vec3 selection_color;
uniform float opacity;
void main() {
    vec3 color = selected ? mix(edge_color, selection_color, 0.8) : edge_color;
    fragment_color = vec4(color, opacity);
}
