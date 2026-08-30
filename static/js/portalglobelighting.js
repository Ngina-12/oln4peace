(function () {
    "use strict";

    function radialTexture(THREE, stops) {
        const canvas = document.createElement("canvas");
        canvas.width = canvas.height = 512;
        const context = canvas.getContext("2d");
        const gradient = context.createRadialGradient(256, 256, 0, 256, 256, 256);

        stops.forEach(function (stop) {
            gradient.addColorStop(stop[0], stop[1]);
        });

        context.fillStyle = gradient;
        context.fillRect(0, 0, 512, 512);

        const texture = new THREE.CanvasTexture(canvas);
        texture.encoding = THREE.sRGBEncoding;
        texture.needsUpdate = true;
        return texture;
    }

    function makeSprite(THREE, texture, scale, position, opacity) {
        const material = new THREE.SpriteMaterial({
            map: texture,
            color: 0xffffff,
            transparent: true,
            opacity: opacity,
            depthWrite: false,
            depthTest: true,
            blending: THREE.AdditiveBlending
        });
        const sprite = new THREE.Sprite(material);
        sprite.scale.set(scale[0], scale[1], 1);
        sprite.position.set(position[0], position[1], position[2]);
        sprite.renderOrder = -2;
        return sprite;
    }

    function addAtmosphere(THREE, scene, radius) {
        const material = new THREE.ShaderMaterial({
            uniforms: {
                upperColor: { value: new THREE.Color(0x6f71ff) },
                lowerColor: { value: new THREE.Color(0xffbd54) }
            },
            vertexShader: [
                "varying vec3 vNormal;",
                "varying vec3 vViewDirection;",
                "void main() {",
                "  vec4 worldPosition = modelMatrix * vec4(position, 1.0);",
                "  vNormal = normalize(mat3(modelMatrix) * normal);",
                "  vViewDirection = normalize(cameraPosition - worldPosition.xyz);",
                "  gl_Position = projectionMatrix * viewMatrix * worldPosition;",
                "}"
            ].join("\n"),
            fragmentShader: [
                "uniform vec3 upperColor;",
                "uniform vec3 lowerColor;",
                "varying vec3 vNormal;",
                "varying vec3 vViewDirection;",
                "void main() {",
                "  float rim = pow(1.0 - max(dot(normalize(vNormal), normalize(vViewDirection)), 0.0), 2.6);",
                "  float lower = 1.0 - smoothstep(-0.85, 0.35, vNormal.y);",
                "  vec3 glow = mix(upperColor, lowerColor, lower);",
                "  gl_FragColor = vec4(glow, rim * 0.72);",
                "}"
            ].join("\n"),
            side: THREE.BackSide,
            transparent: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending
        });

        const atmosphere = new THREE.Mesh(
            new THREE.SphereGeometry(radius * 1.055, 64, 64),
            material
        );
        atmosphere.renderOrder = 2;
        scene.add(atmosphere);
        return atmosphere;
    }

    function apply(THREE, scene, radius) {
        scene.add(new THREE.HemisphereLight(0xfff4dc, 0x12245a, 1.25));

        const key = new THREE.DirectionalLight(0xffdf91, 2.25);
        key.position.set(-3.5, 2.8, 5.5);
        scene.add(key);

        const fill = new THREE.DirectionalLight(0x78bfff, 0.85);
        fill.position.set(4.2, 0.5, 3.2);
        scene.add(fill);

        const lowerLight = new THREE.PointLight(0xffa735, 3.6, 9, 2);
        lowerLight.position.set(0, -2.6, 2.1);
        scene.add(lowerLight);

        const haloTexture = radialTexture(THREE, [
            [0.00, "rgba(255,190,70,0.92)"],
            [0.30, "rgba(139,82,255,0.58)"],
            [0.62, "rgba(48,132,255,0.28)"],
            [1.00, "rgba(15,40,160,0.00)"]
        ]);
        scene.add(makeSprite(THREE, haloTexture, [4.25, 4.25], [0, 0, -0.72], 0.92));

        const underTexture = radialTexture(THREE, [
            [0.00, "rgba(255,239,151,1.00)"],
            [0.24, "rgba(255,177,58,0.88)"],
            [0.58, "rgba(255,105,29,0.28)"],
            [1.00, "rgba(255,80,20,0.00)"]
        ]);
        scene.add(makeSprite(THREE, underTexture, [3.45, 2.15], [0, -1.22, -0.48], 0.96));

        return addAtmosphere(THREE, scene, radius);
    }

    window.OLNGlobeLighting = { apply: apply };
}());
