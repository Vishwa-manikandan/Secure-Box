"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { DEMO_PROJECTS, type DemoProject } from "@/lib/demo-data";

const PROJECT_KEY = "securebox.project";
const PREFERENCES_KEY = "securebox.preferences";

export type Density = "comfortable" | "compact";

interface Preferences {
  density: Density;
  reduceMotion: boolean;
}

interface WorkspaceContextValue {
  projects: DemoProject[];
  activeProject: DemoProject;
  setActiveProject: (id: string) => void;
  density: Density;
  setDensity: (density: Density) => void;
  reduceMotion: boolean;
  setReduceMotion: (enabled: boolean) => void;
  resetLocalState: () => void;
  hydrated: boolean;
}

const DEFAULT_PREFERENCES: Preferences = { density: "comfortable", reduceMotion: false };

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

function readPreferences(): Preferences {
  try {
    const raw = window.localStorage.getItem(PREFERENCES_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<Preferences>;
    return {
      density: parsed.density === "compact" ? "compact" : "comfortable",
      reduceMotion: parsed.reduceMotion === true,
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [projectId, setProjectId] = useState(DEMO_PROJECTS[0].id);
  const [preferences, setPreferences] = useState<Preferences>(DEFAULT_PREFERENCES);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const storedProject = window.localStorage.getItem(PROJECT_KEY);
    if (storedProject && DEMO_PROJECTS.some((project) => project.id === storedProject)) {
      setProjectId(storedProject);
    }
    setPreferences(readPreferences());
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    window.localStorage.setItem(PROJECT_KEY, projectId);
  }, [projectId, hydrated]);

  useEffect(() => {
    if (!hydrated) return;
    window.localStorage.setItem(PREFERENCES_KEY, JSON.stringify(preferences));
    document.documentElement.dataset.density = preferences.density;
    document.documentElement.dataset.reduceMotion = String(preferences.reduceMotion);
  }, [preferences, hydrated]);

  const setActiveProject = useCallback((id: string) => {
    setProjectId(id);
  }, []);

  const resetLocalState = useCallback(() => {
    window.localStorage.removeItem(PROJECT_KEY);
    window.localStorage.removeItem(PREFERENCES_KEY);
    setProjectId(DEMO_PROJECTS[0].id);
    setPreferences(DEFAULT_PREFERENCES);
  }, []);

  const activeProject = useMemo(
    () => DEMO_PROJECTS.find((project) => project.id === projectId) ?? DEMO_PROJECTS[0],
    [projectId],
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      projects: DEMO_PROJECTS,
      activeProject,
      setActiveProject,
      density: preferences.density,
      setDensity: (density) => setPreferences((current) => ({ ...current, density })),
      reduceMotion: preferences.reduceMotion,
      setReduceMotion: (reduceMotion) =>
        setPreferences((current) => ({ ...current, reduceMotion })),
      resetLocalState,
      hydrated,
    }),
    [activeProject, preferences, resetLocalState, setActiveProject, hydrated],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error("useWorkspace must be used inside WorkspaceProvider");
  }
  return context;
}
