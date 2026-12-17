#version 330 core
in vec3 world_position;
in vec3 object_color;
in vec3 world_normal;
out vec4 fragment_color;
uniform bool unlit;
uniform bool round_points;
uniform float point_size;
uniform bool selected;
uniform vec3 selection_color;
uniform float opacity;
void main() {
    float alpha = opacity;
    if (round_points) {
        float distance_to_edge = (0.5 - length(gl_PointCoord - vec2(0.5))) * point_size;
        float coverage = clamp(distance_to_edge, 0.0, 1.0);
        if (coverage <= 0.0) discard;
        alpha *= coverage;
    }
    vec3 color = selected ? mix(object_color, selection_color, 0.8) : object_color;
    if (unlit) {
        fragment_color = vec4(color, alpha);
        return;
    }
    vec3 face_normal = cross(dFdx(world_position), dFdy(world_position));
    vec3 normal = normalize(dot(world_normal, world_normal) > 1e-8 ? world_normal : face_normal);
    float light = 0.55 + 0.45 * abs(dot(normal, normalize(vec3(0.4, -0.5, 1.0))));
    fragment_color = vec4(light * color, alpha);
}
