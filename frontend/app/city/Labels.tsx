// Shows folder names at the front edge of their platform when near, collapsed blocks from further away, and never two labels on top of each other.
"use client";

import { Html } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useRef, useState } from "react";
import { Vector3 } from "three";
import { nodeCenter } from "../../src/city/geometry";
import { pickVisibleLabels, type LabelBox } from "../../src/city/labelCollision";
import { nearbyFolderLabels } from "../../src/city/lod";
import type { CityNode } from "../../src/types/cityModel";

const UPDATE_SECONDS = 0.25;
const CLUSTER_LABEL_DISTANCE = 500;
const CLUSTER_LABEL_COUNT = 15;
const LABEL_HEIGHT_PX = 22;
const LABEL_CHAR_PX = 7;
const LABEL_PADDING_PX = 20;

interface Props {
  folders: CityNode[];
  clusters: CityNode[];
}

interface Placed {
  node: CityNode;
  position: [number, number, number];
  cluster: boolean;
}

const same = (a: Placed[], b: Placed[]) => a.length === b.length && a.every((item, i) => item.node === b[i].node);

function folderPosition(node: CityNode): [number, number, number] {
  const [x] = nodeCenter(node);
  const { position, height, depth } = node.dimensions;
  return [x, position.y + height + 0.3, position.z + depth];
}

function clusterPosition(node: CityNode): [number, number, number] {
  const [x, , z] = nodeCenter(node);
  const { position, height } = node.dimensions;
  return [x, position.y + height + 1.5, z];
}

export function Labels({ folders, clusters }: Props) {
  const [visible, setVisible] = useState<Placed[]>([]);
  const lastUpdate = useRef(-1);
  const projected = useRef(new Vector3());

  useFrame((state) => {
    if (state.clock.elapsedTime - lastUpdate.current < UPDATE_SECONDS) return;
    lastUpdate.current = state.clock.elapsedTime;
    const { x, y, z } = state.camera.position;
    const candidates: Placed[] = [
      ...nearbyFolderLabels(folders, [x, y, z]).map((node) => ({ node, position: folderPosition(node), cluster: false })),
      ...nearbyFolderLabels(clusters, [x, y, z], CLUSTER_LABEL_DISTANCE, CLUSTER_LABEL_COUNT).map((node) => ({
        node,
        position: clusterPosition(node),
        cluster: true,
      })),
    ];
    const boxes = candidates.map((candidate): LabelBox | null => {
      projected.current.set(...candidate.position).project(state.camera);
      if (projected.current.z > 1) return null;
      return {
        x: (projected.current.x * 0.5 + 0.5) * state.size.width,
        y: (-projected.current.y * 0.5 + 0.5) * state.size.height,
        width: candidate.node.name.length * LABEL_CHAR_PX + LABEL_PADDING_PX,
        height: LABEL_HEIGHT_PX,
      };
    });
    const keep = pickVisibleLabels(boxes);
    const next = candidates.filter((_, index) => keep[index]);
    setVisible((previous) => (same(previous, next) ? previous : next));
  });

  return (
    <>
      {visible.map(({ node, position, cluster }) => (
        <Html key={node.id} position={position} center style={{ pointerEvents: "none" }}>
          <span className={cluster ? "city-label cluster" : "city-label"}>{node.name}</span>
        </Html>
      ))}
    </>
  );
}
