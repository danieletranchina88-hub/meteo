"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const html = fs.readFileSync(path.join(__dirname, "../../mappe.html"), "utf8");
function extract(name) {
  const match = html.match(new RegExp("function " + name + "\\([^]*?\\n {6}\\}"));
  assert.ok(match, "non trovo " + name);
  return match[0];
}
const make = (...names) => names.map(extract).join("\n");
const methods = new Function(make("clamp", "getGrid", "sampleNearest", "sampleBilinear",
  "sampleCoarseBilinear", "profileTemperature", "elevationProfileGeometry", "elevationCorrection", "fillRasterPixels")
  + "\nfunction colorFor(value) { return [Math.round(value)+70,0,0,255]; }"
  + "\nreturn {elevationCorrection, elevationProfileGeometry, fillRasterPixels};")();
const grid = v => [v,v,v,v];
const makeProfile = (z,t,extra={}) => ({
  z: z.map(grid), t: t.map(grid),
  nx: 2, ny: 2, lo1: 13, la1: 38, dx: 1, dy: 1, ...extra
});
const cool = makeProfile([800,1500,3000], [15,11,0]);
const inverse = makeProfile([800,1500,3000], [24,19,7]);
const near = (actual, expected) => assert.ok(Math.abs(actual-expected)<1e-8,
  `${actual} ≠ ${expected}`);
const apply = (profile, real, model, base=20) =>
  methods.elevationCorrection(profile, real, model, 13.5, 37.5, base);
near(apply(cool, 400, 0), -5 * 400 / 798);
near(apply(inverse, 400, 0), 4 * 400 / 798);
near(apply(cool, 1500, 0), -9 - 2*11/1500);
near(apply(cool, 800, 700, 16), -1 - 2*4/700);
near(apply(makeProfile([400,1000,2200], [38,22,10]), 900, 600, 24), -2 * 300 / 398);
near(apply(cool, 800, 900), 0.65);
near(apply(cool, 300, 900), 0);
near(apply(cool, 4500, 3900), 0);
near(apply(makeProfile([800,1500,3000], [50,8,0]), 600, 100), 0);
near(apply(makeProfile([800,1500,3000], [50,8,0]), 200, 100), -0.65);
near(apply(makeProfile([null,null,null], [null,null,null]), 200, 100), -0.65);
near(apply(cool, NaN, 0), 0);
near(methods.elevationCorrection(cool, 400, 0, 80, 52, 20), 0);
near(apply(cool, 100, 100), 0);

const elevation = {profile: inverse, trueHeight: [400], modelHeight: [0],
  nativeTemperature: grid(20)};
const mercator = Math.log(Math.tan(Math.PI/4 + 37.5*Math.PI/360));
const params = {width:1,height:1,leftLongitude:13.5,rightLongitude:13.5,
  topMercator:mercator,bottomMercator:mercator,
  fieldMeta:{lo1:13,la1:38,dx:1,dy:1,nx:2,ny:2},
  samplerKind:"bilinear",isWindField:false,fieldGrid:grid(22),
  info:{},activeLayer:"temp",elevation};
const raster = methods.fillRasterPixels(params);
assert.equal(raster.pixels[0], Math.round(22+apply(inverse,400,0))+70,
  "la fusione non influenza l'inversione nativa");
near(raster.stat.maxCorrection, apply(inverse,400,0));
const rawProfile = {
  method: "hypsometric-925-850-700",
  nx: 3, ny: 3, dx: 0.16, dy: 0.16, lo1: 13, la1: 38,
  z: [Array(9).fill(800)],
  t: [[19, 20, 21, 19, 20, 21, 19, 20, 21]]
};
const fine = {nx:17,ny:17,dx:0.02,dy:0.02,lo1:13,la1:38};
const centre = methods.elevationProfileGeometry(rawProfile,fine);
near(centre.lo1,13.07);
near(centre.la1,37.93);
near(centre.lastColumnSpan,0.5625);
near(centre.lastRowSpan,0.5625);
near(methods.elevationCorrection(centre,400,0,13.07,37.93,20),-400/798);
near(methods.elevationCorrection(centre,400,0,13.32,37.68,20),400/798);
assert.strictEqual(methods.elevationProfileGeometry(rawProfile,{...fine,lo1:12}),rawProfile,
  "non spostare griglie di origini diverse");
const native = {...rawProfile,method:"native-model"};
assert.strictEqual(methods.elevationProfileGeometry(native,fine),native,
  "non spostare profili di altro modello/metodo");
console.log("PASS: correzione di quota, inversioni valide, suolo, limiti e parità raster/punto");

