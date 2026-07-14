#version 330 core
in	vec2	tcoordVC;

out vec4	fragOutput;

uniform  int     max_depth;
uniform  int     min_depth;
uniform sampler2D    lidarData;
uniform sampler2D    colormap;

void main()
{
    float x1 = texture(lidarData, tcoordVC).g;
    float x2 = texture(lidarData, tcoordVC).r;
    float normalizedDepth = 65280.0 / (max_depth - min_depth) * x1 + 256.0 / (max_depth - min_depth) * x2 - min_depth / (max_depth - min_depth);
    normalizedDepth = min(max(normalizedDepth, 0.0), 1.0);
    fragOutput = texture(colormap, vec2(0.5, 1.0 - normalizedDepth));
}