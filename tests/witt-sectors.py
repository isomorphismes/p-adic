"""Run with Playwright Chromium. Tests SVG and the literal GLES shaders in
WebGL 1 on the host. Android input, startup and GPU drivers remain separate."""
import ast
import math
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
native = (root / "android/native/witt_native.c").read_text()


def shader(stage):
    lines = native.split(f"static const char *{stage}_shader_source =", 1)[1]
    return "".join(ast.literal_eval(line.strip().removesuffix(";"))
                   for line in lines.split("\n\n", 1)[0].splitlines() if line.strip())


def check_svg(page, digits):
    # SVG grows clockwise from twelve. x0 is the innermost ring.
    assert page.locator("#coords b").all_text_contents() == list(map(str, digits))
    assert page.locator(".ring-label").all_text_contents() == [f"x{i}" for i in range(5)]
    assert page.locator(".sector.selected").count() == 5
    for i, digit in enumerate(digits):
        sector = page.locator(f".sector.selected[data-i='{i}'][data-d='{digit}']")
        assert sector.count() == 1
        angle = math.tau * (digit + .5) / 5 - math.pi / 2
        for offset, expected in [(-1, False), (1, True), (53, True), (55, False)]:
            radius = 54 * (1 + i) + offset
            point = [380 + radius * math.cos(angle), 360 + radius * math.sin(angle)]
            assert sector.evaluate("(s,[x,y]) => s.isPointInFill(new DOMPoint(x,y))", point) == expected
        node = page.locator("#nodes circle").nth(i)
        radius = 81 + 54 * i
        assert abs(float(node.get_attribute("cx")) - (380 + radius * math.cos(angle))) < .001
        assert abs(float(node.get_attribute("cy")) - (360 + radius * math.sin(angle))) < .001


def check_shader(page, digits):
    # The native viewer instead centers zero at twelve and counts
    # counterclockwise. Sample off the connecting chord and after the halo.
    samples = page.evaluate("""([vertex, fragment, digits]) => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 1000;
        const gl = canvas.getContext('webgl');
        if (!gl) throw Error("WebGL 1 required");
        const program = gl.createProgram();
        for (const [stage, source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
            const object = gl.createShader(stage);
            gl.shaderSource(object, source);
            gl.compileShader(object);
            if (!gl.getShaderParameter(object, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(object));
            gl.attachShader(program, object);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
        gl.useProgram(program);
        const pos = gl.getAttribLocation(program,"aPos");
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
        gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
        gl.enableVertexAttribArray(pos);
        gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0);
        const uniform = name => gl.getUniformLocation(program,name);
        gl.uniform2f(uniform("uResolution"),1000,1000);
        gl.uniform1f(uniform("uP"),5);
        gl.uniform1f(uniform("uTime"),4);
        gl.uniform1fv(uniform("uDigits"),digits);
        gl.drawArrays(gl.TRIANGLES,0,3);
        const pixels = new Uint8Array(4000000);
        gl.readPixels(0,0,1000,1000,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
        if (gl.getError() !== gl.NO_ERROR) throw Error("WebGL draw failed");
        function rgb(angle,radius) {
            const x = Math.floor(500+radius*Math.cos(angle));
            const y = Math.floor(500+radius*Math.sin(angle));
            const index = 4*(1000*y+x);
            return Array.from(pixels.slice(index,index+3));
        }
        return digits.map((_,i)=>digits.map((_,d)=>{
            const angle = Math.PI/2 + 2*Math.PI*d/5;
            const r = 85 + i*73;
            return [rgb(angle,r+36.5), ...[7,66].map(dr =>
                Array.from({length:23},(_,j)=>rgb(angle+(j-11)*.05,r+dr)))];
        }));
    }""", [shader("vertex"), shader("fragment"), digits])
    # A chord joining different sectors may cover some interior
    # samples. Exclude it geometrically before comparing the fill.
    def polar(r, angle):
        return complex(r * math.cos(angle), r * math.sin(angle))

    nodes = [polar(121.5 + 73 * i, math.pi / 2 + math.tau * d / 5)
             for i, d in enumerate(digits)]

    def under_chord(point):
        for a, b in zip(nodes, nodes[1:]):
            position = max(0, min(1, ((point - a) / (b - a)).real))
            if abs(point - a - position * (b - a)) < 8:
                return True
        return False

    for i, row in enumerate(samples):
        for digit, (node, inner, outer) in enumerate(row):
            if digit == digits[i]:
                assert node[0] > 245 and node[1] > 200 and node[2] < 120
            expected = (65, 52, 11) if digit == digits[i] else (47, 47, 47)
            for offset, edge in ((7, inner), (66, outer)):
                visible = 0
                for j, color in enumerate(edge):
                    angle = math.pi / 2 + math.tau * digit / 5 + (j - 11) * .05
                    if under_chord(polar(85 + 73 * i + offset, angle)):
                        continue
                    visible += 1
                    assert all(abs(a-b) <= 2 for a, b in zip(color, expected)), (i, digit, j, color)
                assert visible >= 2, (i, digit, offset, visible)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page()
    page.goto((root / "index.html").as_uri())
    page.select_option("#prime", "5")
    pattern = [0, 1, 2, 3, 4]
    for ring, digit in enumerate(pattern):
        page.locator(f".sector[data-i='{ring}'][data-d='{digit}']").dispatch_event("click")
    for digits in (pattern, [0, 1, 1, 3, 4]):
        page.locator(f".sector[data-i='2'][data-d='{digits[2]}']").dispatch_event("click")
        check_svg(page, digits)
        check_shader(page, digits)
    page.focus("#prime")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "randomize"
    assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "solid"
    check_svg(page, [0, 1, 1, 3, 4])
    browser.close()
    print("SVG geometry, keyboard focus and native shader sector interiors passed")
