"use client";

import { useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, OrbitControls, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import type { EligiblePair } from "@/types/market";
import type { AgentLiveState, AgentStatus, ScannerStatusResponse } from "@/types/trading";

interface Office3DProps {
  agents: AgentLiveState[];
  scannerStatus: ScannerStatusResponse | null;
  topPairs: EligiblePair[];
  selectedAgentId: string | null;
  onSelectAgent: (agent: AgentLiveState) => void;
  cameraPreset: "overview" | "core" | "front";
}

function statusHex(status: AgentStatus): string {
  switch (status) {
    case "ANALYZING":
      return "#00f0ff";
    case "APPROVED":
      return "#10b981";
    case "COMPLETED":
      return "#3b82f6";
    case "REJECTED":
      return "#ef4444";
    case "ERROR":
      return "#f59e0b";
    default:
      return "#6366f1";
  }
}

function CentralCommandCore({
  scannerStatus,
}: {
  scannerStatus: ScannerStatusResponse | null;
}) {
  const crystalRef = useRef<THREE.Mesh>(null);
  const outerRingRef = useRef<THREE.Mesh>(null);
  const innerRingRef = useRef<THREE.Mesh>(null);
  const isScanning = scannerStatus?.state === "SCANNING";

  useFrame((_, delta) => {
    const speed = isScanning ? 1.8 : 0.45;
    if (crystalRef.current) {
      crystalRef.current.rotation.y += delta * speed;
      crystalRef.current.position.y = 1.65 + Math.sin(performance.now() * 0.002) * 0.12;
    }
    if (outerRingRef.current) {
      outerRingRef.current.rotation.z += delta * (isScanning ? 1.1 : 0.3);
    }
    if (innerRingRef.current) {
      innerRingRef.current.rotation.z -= delta * (isScanning ? 1.4 : 0.4);
    }
  });

  return (
    <group position={[0, 0, 0]}>
      {/* Central Command Pedestal */}
      <mesh position={[0, 0.35, 0]}>
        <cylinderGeometry args={[1.3, 1.6, 0.7, 32]} />
        <meshStandardMaterial color="#0b132b" metalness={0.7} roughness={0.25} />
      </mesh>
      <mesh position={[0, 0.72, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.15, 1.32, 48]} />
        <meshBasicMaterial color={isScanning ? "#00f0ff" : "#3b82f6"} side={THREE.DoubleSide} />
      </mesh>

      {/* Holographic Rotating Rings */}
      <mesh ref={outerRingRef} position={[0, 1.65, 0]} rotation={[Math.PI / 2.6, 0, 0]}>
        <torusGeometry args={[1.35, 0.025, 12, 64]} />
        <meshStandardMaterial
          color="#00f0ff"
          emissive="#00f0ff"
          emissiveIntensity={isScanning ? 2.0 : 1.0}
        />
      </mesh>
      <mesh ref={innerRingRef} position={[0, 1.65, 0]} rotation={[-Math.PI / 3, 0.4, 0]}>
        <torusGeometry args={[1.05, 0.02, 12, 64]} />
        <meshStandardMaterial
          color="#8b5cf6"
          emissive="#8b5cf6"
          emissiveIntensity={1.2}
        />
      </mesh>

      {/* AI Quantum Core Crystal */}
      <mesh ref={crystalRef} position={[0, 1.65, 0]}>
        <octahedronGeometry args={[0.55, 0]} />
        <meshStandardMaterial
          color={isScanning ? "#00f0ff" : "#3b82f6"}
          emissive={isScanning ? "#00f0ff" : "#3b82f6"}
          emissiveIntensity={isScanning ? 1.8 : 0.9}
          wireframe
        />
      </mesh>

      <Html position={[0, 2.75, 0]} center distanceFactor={13}>
        <div className="pointer-events-none select-none whitespace-nowrap rounded-lg border border-cyan-400/50 bg-[#050814]/90 px-3 py-1.5 text-center shadow-[0_0_20px_rgba(0,240,255,0.25)]">
          <div className="text-[10px] font-bold tracking-widest text-cyan-300">
            QUANT CORE • {scannerStatus?.state ?? "STANDBY"}
          </div>
          <div className="mt-0.5 text-[9px] text-slate-300">
            {scannerStatus?.state === "SCANNING"
              ? `Scanning ${scannerStatus.current_symbol ?? "..."} (${scannerStatus.progress_completed}/${scannerStatus.progress_total})`
              : `Scanned: ${scannerStatus?.total_coins_scanned ?? 0} | Approved: ${scannerStatus?.approved_signals ?? 0}`}
          </div>
        </div>
      </Html>
    </group>
  );
}

function MarketWallScreens({
  topPairs,
  scannerStatus,
}: {
  topPairs: EligiblePair[];
  scannerStatus: ScannerStatusResponse | null;
}) {
  const top4 = topPairs.slice(0, 4);
  return (
    <group position={[0, 2.8, -6.2]}>
      {/* Main Wall Frame */}
      <RoundedBox args={[11.2, 3.0, 0.18]} radius={0.08} smoothness={4}>
        <meshStandardMaterial color="#091128" metalness={0.6} roughness={0.35} />
      </RoundedBox>
      <mesh position={[0, 0, 0.1]}>
        <planeGeometry args={[10.8, 2.65]} />
        <meshStandardMaterial color="#050b1d" emissive="#071530" emissiveIntensity={0.7} />
      </mesh>

      <Html position={[0, 0, 0.14]} transform distanceFactor={9}>
        <div className="w-[540px] select-none rounded-lg border border-cyan-500/40 bg-[#040917]/95 p-3 text-slate-100 shadow-2xl">
          <div className="mb-2 flex items-center justify-between border-b border-cyan-500/20 pb-1.5">
            <span className="text-[11px] font-bold tracking-widest text-cyan-300">
              LIVE BINANCE COMMAND FEED
            </span>
            <span className="text-[10px] text-emerald-400">
              L:{scannerStatus?.long_signals ?? 0} | S:{scannerStatus?.short_signals ?? 0} | W:{scannerStatus?.wait_signals ?? 0}
            </span>
          </div>
          <div className="grid grid-cols-4 gap-2">
            {top4.length > 0 ? (
              top4.map((p) => (
                <div
                  key={p.symbol}
                  className="rounded border border-slate-700/80 bg-[#0a132c] px-2 py-1.5"
                >
                  <div className="text-[10px] font-bold text-white">{p.symbol}</div>
                  <div className="font-mono text-xs text-cyan-300">
                    ${p.last_price.toLocaleString(undefined, { maximumFractionDigits: 4 })}
                  </div>
                  <div
                    className={`font-mono text-[10px] ${
                      p.price_change_pct_24h >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {p.price_change_pct_24h >= 0 ? "+" : ""}
                    {p.price_change_pct_24h.toFixed(2)}%
                  </div>
                </div>
              ))
            ) : (
              <div className="col-span-4 py-3 text-center text-[11px] text-slate-400">
                Awaiting live Binance ticker stream...
              </div>
            )}
          </div>
        </div>
      </Html>
    </group>
  );
}

function AgentWorkstation({
  agent,
  position,
  rotationY,
  selected,
  onSelect,
}: {
  agent: AgentLiveState;
  position: [number, number, number];
  rotationY: number;
  selected: boolean;
  onSelect: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const beaconRef = useRef<THREE.Mesh>(null);
  const color = statusHex(agent.status);
  const isAnalyzing = agent.status === "ANALYZING";

  useFrame((_, delta) => {
    if (beaconRef.current) {
      beaconRef.current.rotation.y += delta * (isAnalyzing ? 3.5 : 0.8);
      const scale = isAnalyzing ? 1.0 + Math.sin(performance.now() * 0.01) * 0.2 : 1.0;
      beaconRef.current.scale.setScalar(scale);
    }
  });

  return (
    <group
      position={position}
      rotation={[0, rotationY, 0]}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={() => {
        setHovered(false);
        document.body.style.cursor = "auto";
      }}
    >
      {/* Floor Pad */}
      <mesh position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.92, 1.04, 32]} />
        <meshBasicMaterial
          color={selected ? "#ffffff" : color}
          transparent
          opacity={selected || hovered ? 0.95 : 0.45}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Desk Base */}
      <RoundedBox args={[1.65, 0.72, 0.85]} position={[0, 0.36, 0]} radius={0.05} smoothness={3}>
        <meshStandardMaterial
          color={selected ? "#13224a" : "#0b142d"}
          metalness={0.65}
          roughness={0.3}
        />
      </RoundedBox>

      {/* Neon Desk Trim */}
      <mesh position={[0, 0.73, 0.42]}>
        <boxGeometry args={[1.55, 0.03, 0.03]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.6} />
      </mesh>

      {/* Left & Right Angled Monitors */}
      <mesh position={[-0.42, 1.02, -0.15]} rotation={[0, 0.22, 0]}>
        <boxGeometry args={[0.68, 0.42, 0.04]} />
        <meshStandardMaterial
          color="#061126"
          emissive={color}
          emissiveIntensity={hovered || selected ? 0.6 : 0.25}
        />
      </mesh>
      <mesh position={[0.42, 1.02, -0.15]} rotation={[0, -0.22, 0]}>
        <boxGeometry args={[0.68, 0.42, 0.04]} />
        <meshStandardMaterial
          color="#061126"
          emissive={color}
          emissiveIntensity={hovered || selected ? 0.6 : 0.25}
        />
      </mesh>

      {/* AI Status Beacon */}
      <mesh ref={beaconRef} position={[0, 1.48, -0.1]}>
        <icosahedronGeometry args={[0.17, 0]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={isAnalyzing ? 2.2 : 1.1}
        />
      </mesh>

      {/* Floating Station Plate */}
      <Html position={[0, 1.98, 0]} center distanceFactor={12}>
        <button
          type="button"
          onClick={onSelect}
          className={`min-w-[120px] rounded-lg border px-2 py-1 text-left backdrop-blur transition ${
            selected
              ? "border-white bg-[#0a1432]/95 shadow-[0_0_18px_rgba(255,255,255,0.35)]"
              : "border-cyan-500/35 bg-[#050814]/90 hover:border-cyan-300"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-[9px] font-bold text-slate-400">
              {agent.agent_id.replace("_", " ")}
            </span>
            <span
              className="rounded px-1 py-0.5 text-[8px] font-bold"
              style={{
                backgroundColor: `${color}22`,
                color,
                border: `1px solid ${color}55`,
              }}
            >
              {agent.status}
            </span>
          </div>
          <div className="mt-0.5 truncate text-[10px] font-bold text-white">
            {agent.agent_name}
          </div>
          <div className="truncate text-[9px] text-cyan-300/90">
            {agent.current_symbol ?? "STANDBY"}
          </div>
        </button>
      </Html>
    </group>
  );
}

function CameraRig({ preset }: { preset: "overview" | "core" | "front" }) {
  const controlsRef = useRef<OrbitControlsImpl>(null);

  useFrame(({ camera }) => {
    const targetPos =
      preset === "core"
        ? new THREE.Vector3(0, 4.5, 6.2)
        : preset === "front"
        ? new THREE.Vector3(0, 6.8, 13.5)
        : new THREE.Vector3(9.5, 7.8, 11.2);
    // Smoothly nudge only when preset changes? Keep manual OrbitControls smooth without fighting drag.
    void targetPos;
    void camera;
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.06}
      minDistance={4.5}
      maxDistance={23}
      maxPolarAngle={Math.PI / 2.08}
      target={[0, 1.1, -0.6]}
    />
  );
}

export function Office3D({
  agents,
  scannerStatus,
  topPairs,
  selectedAgentId,
  onSelectAgent,
  cameraPreset,
}: Office3DProps) {
  // Position 10 workstations in two concentric curved arcs facing the Command Core
  const stationPositions = useMemo(() => {
    return agents.map((_, idx) => {
      const isInner = idx < 5;
      const arcIndex = isInner ? idx : idx - 5;
      const radius = isInner ? 4.4 : 6.7;
      const angleSpread = isInner ? Math.PI * 0.95 : Math.PI * 1.1;
      const angle = -angleSpread / 2 + (arcIndex / 4) * angleSpread + Math.PI / 2;
      const x = Math.cos(angle) * radius;
      const z = Math.sin(angle) * radius - 0.8;
      const rotY = Math.atan2(-x, -z);
      return { pos: [x, 0, z] as [number, number, number], rotY };
    });
  }, [agents]);

  const initialCameraPos: [number, number, number] =
    cameraPreset === "core"
      ? [0, 4.6, 6.5]
      : cameraPreset === "front"
      ? [0, 6.8, 13.5]
      : [8.8, 7.6, 10.8];

  return (
    <div className="relative h-[460px] w-full overflow-hidden rounded-2xl border border-cyan-500/30 bg-[#040714] md:h-[520px]">
      <Canvas
        key={cameraPreset}
        camera={{ position: initialCameraPos, fov: 46 }}
        dpr={[1, 1.75]}
      >
        <color attach="background" args={["#040714"]} />
        <fog attach="fog" args={["#040714", 15, 34]} />

        <ambientLight intensity={0.45} />
        <pointLight position={[0, 6, 0]} intensity={25} color="#00f0ff" />
        <pointLight position={[-6, 4, 4]} intensity={12} color="#8b5cf6" />
        <pointLight position={[6, 4, 4]} intensity={12} color="#10b981" />

        {/* Cyber Floor */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.01, 0]}>
          <planeGeometry args={[40, 40]} />
          <meshStandardMaterial color="#050918" metalness={0.8} roughness={0.35} />
        </mesh>
        <gridHelper args={[32, 32, "#00f0ff", "#112244"]} position={[0, 0.005, 0]} />

        <CentralCommandCore scannerStatus={scannerStatus} />
        <MarketWallScreens topPairs={topPairs} scannerStatus={scannerStatus} />

        {agents.map((agent, i) => (
          <AgentWorkstation
            key={agent.agent_id}
            agent={agent}
            position={stationPositions[i]?.pos ?? [0, 0, 0]}
            rotationY={stationPositions[i]?.rotY ?? 0}
            selected={agent.agent_id === selectedAgentId}
            onSelect={() => onSelectAgent(agent)}
          />
        ))}

        <CameraRig preset={cameraPreset} />
      </Canvas>

      <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg border border-cyan-500/25 bg-[#050814]/85 px-3 py-1.5 text-[11px] text-slate-300 backdrop-blur">
        Drag to rotate • Scroll to zoom • Click any AI Agent desk to inspect live analysis
      </div>
    </div>
  );
}
