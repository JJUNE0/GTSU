#version 330 core
in	vec2	tcoordVC;

out vec4	fragOutput;

uniform sampler2D    s2_depth;

float LinearizeDepth(in vec2 uv)
{
    float zNear = 0.1;    // TODO: Replace by the zNear of your perspective projection
    float zFar  = 100.0; // TODO: Replace by the zFar  of your perspective projection
    float depth = texture(s2_depth, uv).x;
    if (depth == 1.0) {
        return 1.0;
    }
    return (2.0 * zNear) / (zFar + zNear - depth * (zFar - zNear));
}

void main()
{
    float c = LinearizeDepth(tcoordVC);
    fragOutput = vec4(c, c, c, 1.0f);
    if (c == 1.0f) {
        fragOutput = vec4(c, c, c, 0.0f);

    }
    // fragOutput =texture(s2_depth, tcoordVC);
    // fragOutput = vec4(tcoordVC, 1.0f, 1.0f);
}