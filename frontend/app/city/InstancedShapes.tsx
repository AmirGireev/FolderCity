// Draws many architecture shapes (boxes, cylinders or spheres) with one draw call, blinks the selected one and makes them clickable.
"use client";

import { useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { useLayoutEffect, useRef } from "react";
import { Color, InstancedMesh, Object3D } from "three";
import type { ArchShape, ShapeKind } from "../../src/city/architecture";
import { BLINK_SPEED, blinkAmount } from "../../src/city/blink";
import { architectureColor } from "../../src/city/colors";
import { useCityStore } from "../../src/city/store";

const helper = new Object3D();
const tint = new Color();
const WHITE = new Color("#ffffff");
const CLICK_DRAG_LIMIT = 4;
const SELECTED_GROWTH = 0.15;

export function InstancedShapes({ shapes, geometry }: { shapes: ArchShape[]; geometry: ShapeKind }) {
  const meshRef = useRef<InstancedMesh>(null);
  const invalidate = useThree((state) => state.invalidate);
  const selectedArchId = useCityStore((state) => state.selectedArchId);

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    shapes.forEach((shape, index) => {
      const grow = shape.archId === selectedArchId ? SELECTED_GROWTH : 0;
      helper.position.set(...shape.position);
      helper.scale.set(shape.scale[0] + grow, shape.scale[1] + grow, shape.scale[2] + grow);
      helper.updateMatrix();
      mesh.setMatrixAt(index, helper.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    invalidate();
  }, [shapes, selectedArchId, invalidate]);

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    shapes.forEach((shape, index) => {
      mesh.setColorAt(index, tint.set(architectureColor(shape.kind)));
    });
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    invalidate();
  }, [shapes, selectedArchId, invalidate]);

  useFrame(({ clock }) => {
    const mesh = meshRef.current;
    if (!mesh || !mesh.instanceColor || selectedArchId === null) return;
    const amount = blinkAmount(clock.elapsedTime * BLINK_SPEED);
    let found = false;
    shapes.forEach((shape, index) => {
      if (shape.archId !== selectedArchId) return;
      mesh.setColorAt(index, tint.set(architectureColor(shape.kind)).lerp(WHITE, amount));
      found = true;
    });
    if (!found) return;
    mesh.instanceColor.needsUpdate = true;
    invalidate();
  });

  if (shapes.length === 0) return null;

  const pick = (event: ThreeEvent<MouseEvent | PointerEvent>) =>
    event.instanceId === undefined ? undefined : shapes[event.instanceId];

  return (
    <instancedMesh
      key={`${geometry}-${shapes.length}`}
      ref={meshRef}
      args={[undefined, undefined, shapes.length]}
      castShadow
      onPointerOver={() => (document.body.style.cursor = "pointer")}
      onPointerOut={() => (document.body.style.cursor = "")}
      onClick={(event) => {
        const shape = pick(event);
        if (!shape || event.delta > CLICK_DRAG_LIMIT) return;
        event.stopPropagation();
        useCityStore.getState().selectArch(shape.archId);
      }}
    >
      {geometry === "box" && <boxGeometry args={[1, 1, 1]} />}
      {geometry === "cylinder" && <cylinderGeometry args={[0.5, 0.5, 1, 24]} />}
      {geometry === "sphere" && <sphereGeometry args={[0.5, 24, 16]} />}
      <meshStandardMaterial emissive="#ffffff" emissiveIntensity={0.12} />
    </instancedMesh>
  );
}
