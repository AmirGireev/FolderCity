// Writes each open folder's own name flat onto the front edge of its platform, for the platforms near the camera.
"use client";

import { Text } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useRef, useState } from "react";
import { nodeCenter } from "../../src/city/geometry";
import { nearbyFolderLabels } from "../../src/city/lod";
import { folderNameLayout } from "../../src/city/folderName";
import type { CityNode } from "../../src/types/cityModel";

const FONT_URL = "/fonts/Geist-Regular.ttf";
const UPDATE_SECONDS = 0.25;
const NAME_MAX_DISTANCE = 220;
const NAME_MAX_COUNT = 80;
const LIFT = 0.04;

const same = (a: CityNode[], b: CityNode[]) => a.length === b.length && a.every((node, index) => node === b[index]);

export function FolderNames({ folders }: { folders: CityNode[] }) {
  const [visible, setVisible] = useState<CityNode[]>([]);
  const lastUpdate = useRef(-1);

  useFrame((state) => {
    if (state.clock.elapsedTime - lastUpdate.current < UPDATE_SECONDS) return;
    lastUpdate.current = state.clock.elapsedTime;
    const { x, y, z } = state.camera.position;
    const next = nearbyFolderLabels(folders, [x, y, z], NAME_MAX_DISTANCE, NAME_MAX_COUNT);
    setVisible((previous) => (same(previous, next) ? previous : next));
  });

  return (
    <>
      {visible.map((node) => {
        const layout = folderNameLayout(node);
        if (!layout) return null;
        const [centerX] = nodeCenter(node);
        return (
          <Text
            key={node.id}
            font={FONT_URL}
            position={[centerX, layout.y + LIFT, layout.z]}
            rotation={[-Math.PI / 2, 0, 0]}
            fontSize={layout.fontSize}
            anchorX="center"
            anchorY="middle"
            color="#f0f6fc"
            outlineWidth={layout.fontSize * 0.06}
            outlineColor="#0d1117"
            raycast={() => null}
          >
            {layout.text}
          </Text>
        );
      })}
    </>
  );
}
