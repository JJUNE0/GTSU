#version 330 core
out vec4 FragColor;

in vec2 TexCoords;
flat in int isVisible;

uniform sampler2D pointTex;

void main()
{    
    FragColor = texture(pointTex, TexCoords);
    if (isVisible == 0)
        FragColor = vec4(1.f, 1.f, 1.f, 0.f);
}