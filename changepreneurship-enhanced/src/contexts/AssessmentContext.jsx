import React, {
  createContext,
  useContext,
  useCallback,
  useReducer,
  useEffect,
  useLayoutEffect,
  useState,
  useRef,
  useMemo,
} from "react";
import { useAuth } from "./AuthContext.jsx";
import apiService from "../services/api";
import { createAssessmentSaveCoordinator } from "./assessmentSaveCoordinator";
import { buildAssessmentResponseWirePayload } from "./assessmentResponseWire";
import {
  advancePhaseEditRevision,
  canEditAssessment,
  canApplyHydratedPhase,
  capturePhaseEditRevisions,
  createAssessmentHydrationState,
  isPhaseEditRevisionCurrent,
  isAssessmentHydratedForOwner,
  resolveAssessmentHydrationBatch,
} from "./assessmentHydrationState.js";
import {
  captureAssessmentOwnerGeneration,
  runOwnerBoundCallback,
} from "./assessmentOwnerGeneration.js";
import { flattenAssessmentResponses } from "./assessmentResponseState.js";
import {
  PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
  buildCanonicalAssessmentPhasePatch,
  resolveCanonicalPhaseCompletion,
  resolvePhaseSummaryResult,
} from "./phaseSummaryState.js";
import AdaptiveAssessmentEngine, {
  USER_PROFILE_TYPES,
  ASSESSMENT_PATHS,
} from "./AdaptiveAssessmentEngine";

// Initial state with all seven assessment phases
const initialState = {
  currentPhase: null,
  // Starting point selected during onboarding
  startingPoint: null,
  // Adaptive profile detected from responses
  adaptiveProfile: {
    profileType: null,        // USER_PROFILE_TYPES value
    profileConfidence: 0,
    detectedAt: null,
    path: null,               // ASSESSMENT_PATHS value
  },
  assessmentData: {
    "self_discovery": {
      completed: false,
      progress: 0,
      responses: {},
      archetype: null,
      insights: {},
    },
    "idea_discovery": {
      completed: false,
      progress: 0,
      responses: {},
      opportunities: [],
      selectedIdeas: [],
    },
    "market_research": {
      completed: false,
      progress: 0,
      responses: {},
      competitorAnalysis: {},
      marketValidation: {},
      targetMarket: {},
      marketSize: {},
    },
    "business_pillars": {
      completed: false,
      progress: 0,
      responses: {},
      customerSegment: {},
      businessPlan: {},
      valueProposition: {},
      revenueModel: {},
    },
    "product_concept_testing": {
      completed: false,
      progress: 0,
      responses: {},
      conceptTests: [],
      customerFeedback: {},
      productValidation: {},
      pricingStrategy: {},
    },
    "business_development": {
      completed: false,
      progress: 0,
      responses: {},
      strategicDecisions: {},
      resourceAllocation: {},
      partnerships: {},
      growthStrategy: {},
    },
    "business_prototype_testing": {
      completed: false,
      progress: 0,
      responses: {},
      prototypeResults: {},
      marketTesting: {},
      businessModelValidation: {},
      scalingPlan: {},
    },
  },
  userProfile: {
    firstName: "",
    lastName: "",
    email: "",
    age: null,
    location: "",
    currentRole: "",
    experience: 0,
    socialMediaConnected: false,
  },
};

// Action types
const ACTIONS = {
  UPDATE_PHASE: "UPDATE_PHASE",
  UPDATE_RESPONSE: "UPDATE_RESPONSE",
  UPDATE_PROGRESS: "UPDATE_PROGRESS",
  COMPLETE_PHASE: "COMPLETE_PHASE",
  UPDATE_PROFILE: "UPDATE_PROFILE",
  CALCULATE_ARCHETYPE: "CALCULATE_ARCHETYPE",
  SAVE_OPPORTUNITY: "SAVE_OPPORTUNITY",
  UPDATE_INSIGHTS: "UPDATE_INSIGHTS",
  RESET_ASSESSMENT: "RESET_ASSESSMENT",
  BULK_UPDATE_PHASE_DATA: "BULK_UPDATE_PHASE_DATA",
  SET_STARTING_POINT: "SET_STARTING_POINT",
  DETECT_ADAPTIVE_PROFILE: "DETECT_ADAPTIVE_PROFILE",
};

// Reducer
function assessmentReducer(state, action) {
  switch (action.type) {
    case ACTIONS.UPDATE_PHASE:
      return { ...state, currentPhase: action.payload };

    case ACTIONS.UPDATE_RESPONSE: {
      const { phase, questionId, answer, section } = action.payload;
      if (!state.assessmentData[phase]) {
        console.warn(
          `Phase '${phase}' does not exist. Creating default structure.`
        );
        return {
          ...state,
          assessmentData: {
            ...state.assessmentData,
            [phase]: {
              completed: false,
              progress: 0,
              responses: { [section || "general"]: { [questionId]: answer } },
            },
          },
        };
      }
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          [phase]: {
            ...state.assessmentData[phase],
            responses: {
              ...state.assessmentData[phase].responses,
              [section || "general"]: {
                ...state.assessmentData[phase].responses[section || "general"],
                [questionId]: answer,
              },
            },
          },
        },
      };
    }

    case ACTIONS.UPDATE_PROGRESS: {
      const { phase: progressPhase, progress } = action.payload;
      if (!state.assessmentData[progressPhase]) return state;
      const currentPhaseData = state.assessmentData[progressPhase];
      const revokesCompletion = progress < 100;
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          [progressPhase]: {
            ...currentPhaseData,
            progress,
            completed: revokesCompletion
              ? false
              : currentPhaseData.completed,
            completedAt: revokesCompletion
              ? null
              : currentPhaseData.completedAt,
          },
        },
      };
    }

    case ACTIONS.COMPLETE_PHASE: {
      const phaseToComplete = action.payload;
      if (!state.assessmentData[phaseToComplete]) return state;
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          [phaseToComplete]: {
            ...state.assessmentData[phaseToComplete],
            completed: true,
            progress: 100,
          },
        },
      };
    }

    case ACTIONS.UPDATE_PROFILE:
      return {
        ...state,
        userProfile: { ...state.userProfile, ...action.payload },
      };

    case ACTIONS.CALCULATE_ARCHETYPE:
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          "self_discovery": {
            ...state.assessmentData["self_discovery"],
            archetype: action.payload.archetype,
            insights: action.payload.insights,
          },
        },
      };

    case ACTIONS.SAVE_OPPORTUNITY:
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          "idea_discovery": {
            ...state.assessmentData["idea_discovery"],
            opportunities: [
              ...state.assessmentData["idea_discovery"].opportunities,
              action.payload,
            ],
          },
        },
      };

    case ACTIONS.UPDATE_INSIGHTS: {
      const { phase, insights } = action.payload;
      if (!state.assessmentData[phase]) return state;
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          [phase]: {
            ...state.assessmentData[phase],
            insights: {
              ...state.assessmentData[phase].insights,
              ...insights,
            },
          },
        },
      };
    }

    case ACTIONS.BULK_UPDATE_PHASE_DATA: {
      const { phase, data } = action.payload;
      const currentPhaseData = state.assessmentData[phase] || {
        completed: false,
        progress: 0,
        responses: {},
      };
      return {
        ...state,
        assessmentData: {
          ...state.assessmentData,
          [phase]: {
            ...currentPhaseData,
            ...data,
          },
        },
      };
    }

    case ACTIONS.RESET_ASSESSMENT:
      return initialState;

    case ACTIONS.SET_STARTING_POINT:
      return { ...state, startingPoint: action.payload };

    case ACTIONS.DETECT_ADAPTIVE_PROFILE:
      return {
        ...state,
        adaptiveProfile: {
          profileType: action.payload.profileType,
          profileConfidence: action.payload.confidence,
          detectedAt: new Date().toISOString(),
          path: action.payload.path || null,
        },
      };

    default:
      return state;
  }
}

// Archetypes (condensed; same as previous file)
export const ENTREPRENEUR_ARCHETYPES = {
  "visionary-builder": {
    name: "Visionary Builder",
    description: "I want to create something that changes the world",
    traits: [
      "Innovation-focused",
      "Long-term thinking",
      "High risk tolerance",
      "Transformative solutions",
    ],
    businessFocus: "Innovation, disruption, major impact",
    timeHorizon: "10+ years",
    examples: ["Tech startups", "Revolutionary products", "Social movements"],
  },
  "practical-problem-solver": {
    name: "Practical Problem-Solver",
    description: "I see problems everywhere and know how to fix them",
    traits: [
      "Solution-oriented",
      "Practical approach",
      "Customer-focused",
      "Immediate impact",
    ],
    businessFocus: "Useful products/services, customer solutions",
    timeHorizon: "3-5 years",
    examples: [
      "Service businesses",
      "Consulting",
      "Improved traditional offerings",
    ],
  },
  "lifestyle-freedom-seeker": {
    name: "Lifestyle Freedom-Seeker",
    description: "I want a business that gives me the life I want",
    traits: [
      "Work-life balance",
      "Personal freedom",
      "Flexible approach",
      "Lifestyle alignment",
    ],
    businessFocus: "Sustainable income, work-life balance",
    timeHorizon: "Flexible",
    examples: ["Online businesses", "Freelancing", "Location-independent work"],
  },
  "security-focused-builder": {
    name: "Security-Focused Builder",
    description: "I want to build something stable for my family's future",
    traits: [
      "Risk-averse",
      "Family-focused",
      "Steady growth",
      "Financial security",
    ],
    businessFocus: "Stable income, asset building, predictable growth",
    timeHorizon: "Long-term (steady growth)",
    examples: [
      "Traditional businesses",
      "Franchises",
      "Established industries",
    ],
  },
  "purpose-driven-changemaker": {
    name: "Purpose-Driven Changemaker",
    description: "My business must make a positive difference in the world",
    traits: [
      "Mission-driven",
      "Social impact",
      "Community-focused",
      "Values-based",
    ],
    businessFocus: "Social value creation, community benefit",
    timeHorizon: "Long-term (mission-focused)",
    examples: ["Social enterprises", "B Corps", "Mission-driven companies"],
  },
  "opportunistic-entrepreneur": {
    name: "Opportunistic Entrepreneur",
    description: "I spot opportunities and move fast to capture them",
    traits: [
      "Market-responsive",
      "Quick decision-making",
      "Profit-focused",
      "Adaptable",
    ],
    businessFocus: "Market responsiveness, competitive advantage",
    timeHorizon: "Short to medium-term",
    examples: ["Trading", "Trend-based businesses", "Multiple ventures"],
  },
};

// Phase validation helper
const validatePhase = (phase) => {
  const validPhases = [
    "self_discovery",
    "idea_discovery",
    "market_research",
    "business_pillars",
    "product_concept_testing",
    "business_development",
    "business_prototype_testing",
  ];
  if (!validPhases.includes(phase)) {
    return false;
  }
  return true;
};

// Context
const AssessmentContext = createContext();

export function AssessmentProvider({ children }) {
  const [state, dispatch] = useReducer(assessmentReducer, initialState);
  const assessmentDataRef = useRef(state.assessmentData);
  assessmentDataRef.current = state.assessmentData;
  const { user, isAuthenticated } = useAuth();
  const activeOwnerId = isAuthenticated ? user?.id ?? null : null;
  const capturedActiveSession = apiService.captureSession();
  const activeSessionGeneration = capturedActiveSession.generation;
  const activeSessionToken = capturedActiveSession.token;
  const activeSession = useMemo(() => ({
    token: activeSessionToken,
    generation: activeSessionGeneration,
  }), [activeSessionGeneration, activeSessionToken]);
  const activeOwnerGenerationKey = activeOwnerId === null
    ? null
    : `${activeOwnerId}:${activeSessionGeneration}`;

  // Adaptive engine (memoised, no re-instantiation on render)
  const adaptiveEngine = useMemo(() => new AdaptiveAssessmentEngine(), []);

  // Phase completion summary panel
  const [phaseSummary, setPhaseSummary] = useState(null); // { phaseId, data } | null
  const phaseSummaryAfterRef = useRef(null); // owner-bound callback to run when dismissed
  const [assessmentHydration, setAssessmentHydration] = useState(
    () => createAssessmentHydrationState(
      activeOwnerId,
      undefined,
      activeOwnerGenerationKey,
    ),
  );
  const [hydrationAttempt, setHydrationAttempt] = useState(0);
  const [saveStates, setSaveStates] = useState({});
  const assessmentIdsRef = useRef({});
  const phaseEditRevisionsRef = useRef({});
  const saveCoordinatorRef = useRef(null);
  if (!saveCoordinatorRef.current) {
    saveCoordinatorRef.current = createAssessmentSaveCoordinator((phase, nextState) => {
      setSaveStates(current => ({ ...current, [phase]: nextState }));
    });
  }

  const clearSaveTracking = useCallback((ownerId = null) => {
    assessmentIdsRef.current = {};
    phaseEditRevisionsRef.current = {};
    saveCoordinatorRef.current.reset(ownerId);
    setSaveStates({});
  }, []);

  const markPhaseEdited = (phase) => {
    return advancePhaseEditRevision(phaseEditRevisionsRef.current, phase);
  };

  useLayoutEffect(() => {
    if (
      saveCoordinatorRef.current.getOwnerId()
      === activeOwnerGenerationKey
    ) return;
    clearSaveTracking(activeOwnerGenerationKey);
    phaseSummaryAfterRef.current = null;
    setPhaseSummary(null);
    setAssessmentHydration(createAssessmentHydrationState(
      activeOwnerId,
      undefined,
      activeOwnerGenerationKey,
    ));
    dispatch({ type: ACTIONS.RESET_ASSESSMENT });
  }, [activeOwnerGenerationKey, activeOwnerId, clearSaveTracking]);

  // Auto-detect adaptive profile once we have 5+ responses
  useEffect(() => {
    const allResponses = {};
    Object.values(state.assessmentData).forEach(phData => {
      Object.values(phData.responses || {}).forEach(sectionMap => {
        if (typeof sectionMap === 'object' && sectionMap !== null) {
          Object.assign(allResponses, sectionMap);
        }
      });
    });
    const count = Object.keys(allResponses).length;
    if (count >= 5) {
      try {
        const detection = adaptiveEngine.profileDetector.detectProfile(allResponses);
        if (detection?.profileType && detection.profileType !== state.adaptiveProfile.profileType) {
          dispatch({ type: ACTIONS.DETECT_ADAPTIVE_PROFILE, payload: detection });
        }
      } catch (_) { /* engine may not be ready yet */ }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.assessmentData]);

  // Load from localStorage on mount
  // REMOVED: localStorage loading - using backend as single source of truth
  // useEffect to load from localStorage has been removed

  // REMOVED: localStorage persistence - using backend as single source of truth  
  // useEffect to save to localStorage has been removed

  // Sync authenticated users with backend data - BACKEND IS SINGLE SOURCE OF TRUTH
  useEffect(() => {
    if (
      !isAuthenticated
      || !activeOwnerId
      || !activeOwnerGenerationKey
    ) return;
    
    let isCancelled = false;
    const hydrationStamp = saveCoordinatorRef.current.stamp();
    const hydrationOwnerId = activeOwnerId;
    const hydrationOwnerGenerationKey = activeOwnerGenerationKey;
    const hydrationEditRevisions = capturePhaseEditRevisions(
      phaseEditRevisionsRef.current
    );
    const hydrationIsCurrent = () => (
      !isCancelled
      && saveCoordinatorRef.current.isCurrent(hydrationStamp)
      && apiService.isSessionCurrent(activeSession)
    );
    const setCurrentHydrationStatus = (status) => {
      if (!hydrationIsCurrent()) return;
      setAssessmentHydration(createAssessmentHydrationState(
        hydrationOwnerId,
        status,
        hydrationOwnerGenerationKey,
      ));
    };
    setCurrentHydrationStatus('loading');

    const groupResponsesBySection = (responses = []) => {
      return responses.reduce((sections, response) => {
        const sectionKey = response.section_id || "general";
        if (!sections[sectionKey]) sections[sectionKey] = {};
        sections[sectionKey][response.question_id] = response.response_value;
        return sections;
      }, {});
    };

    const assignPhaseData = (phasePayloads) => {
      Object.entries(phasePayloads).forEach(([phase, data]) => {
        if (!canApplyHydratedPhase({
          currentRevisions: phaseEditRevisionsRef.current,
          phase,
          snapshotRevisions: hydrationEditRevisions,
        })) return;
        dispatch({
          type: ACTIONS.BULK_UPDATE_PHASE_DATA,
          payload: { phase, data },
        });
      });
    };

    const buildPhasePayload = (phaseId, baseData) => ({
      ...initialState.assessmentData[phaseId],
      ...baseData,
    });

    const sarahPhaseMap = {
      "Self Discovery Assessment": "self_discovery",
      "Idea Discovery Assessment": "idea_discovery",
      "Market Research": "market_research",
      "Business Pillars Planning": "business_pillars",
      "Product Concept Testing": "product_concept_testing",
      "Business Development": "business_development",
      "Business Prototype Testing": "business_prototype_testing",
    };

    const hydrateFromCompleteExport = async () => {
      if (!hydrationIsCurrent()) return false;
      try {
        const exportResult = await apiService.get(
          `/dashboard/complete-user/export/${encodeURIComponent(hydrationOwnerId)}`,
        );
        if (!hydrationIsCurrent()) return false;
        if (!exportResult.success) return false;
        const exportData = exportResult.data;
        if (!exportData?.assessments) return false;

        const payloads = {};
        exportData.assessments.forEach((assessment) => {
          const phaseId = sarahPhaseMap[assessment.phase_name];
          if (!phaseId) return;
          payloads[phaseId] = buildPhasePayload(phaseId, {
            completed: true,
            progress: Math.round(assessment.progress_percentage || 100),
            responses: groupResponsesBySection(assessment.responses),
            completedAt: new Date().toISOString(),
          });
        });

        if (!hydrationIsCurrent()) return false;
        assignPhaseData(payloads);
        return true;
      } catch (error) {
        console.error(
          "Failed to hydrate from complete user export:",
          error?.name || "unknown error",
        );
        return false;
      }
    };

    const syncFromServer = async () => {
      if (!hydrationIsCurrent()) return;
      try {
        const phasesResult = await apiService.getAssessmentPhases();
        
        if (
          !phasesResult.success
          || !Array.isArray(phasesResult.data?.phases)
        ) {
          if (
            user?.username === "sarah_chen_founder"
            && await hydrateFromCompleteExport()
          ) {
            setCurrentHydrationStatus('ready');
            return;
          }
          throw new Error("assessment phase list unavailable");
        }

        const loadedPhases = await Promise.all(
          phasesResult.data.phases.map(async (phase) => {
            if (!validatePhase(phase.id)) return;

            const baseData = {
              completed: Boolean(phase.is_completed),
              progress: Math.round(phase.progress_percentage || 0),
              assessmentId: phase.assessment_id,
              startedAt: phase.started_at,
              completedAt: phase.completed_at,
              responses: {},
            };

            if (phase.assessment_id) {
              const responsesResult = await apiService.getAssessmentResponses(
                phase.assessment_id
              );

              if (
                !responsesResult.success
                || !Array.isArray(responsesResult.data?.responses)
              ) {
                return { phaseId: phase.id, success: false };
              }
              baseData.responses = groupResponsesBySection(
                responsesResult.data.responses
              );
            }

            return {
              assessmentId: phase.assessment_id || null,
              payload: buildPhasePayload(phase.id, baseData),
              phaseId: phase.id,
              success: true,
            };
          })
        );

        if (!hydrationIsCurrent()) return;
        const hydrationBatch = resolveAssessmentHydrationBatch(loadedPhases);
        if (!hydrationBatch.success) {
          throw new Error("assessment responses unavailable");
        }

        Object.entries(hydrationBatch.assessmentIds).forEach(
          ([phaseId, assessmentId]) => {
          if (canApplyHydratedPhase({
            currentRevisions: phaseEditRevisionsRef.current,
            phase: phaseId,
            snapshotRevisions: hydrationEditRevisions,
          })) {
            assessmentIdsRef.current[phaseId] = assessmentId;
          }
          },
        );
        assignPhaseData(hydrationBatch.phasePayloads);
        setCurrentHydrationStatus('ready');
      } catch (error) {
        if (!hydrationIsCurrent()) return;
        console.error(
          "Failed to sync assessment data from backend:",
          error?.name || "unknown error",
        );
        if (
          user?.username === "sarah_chen_founder"
          && await hydrateFromCompleteExport()
        ) {
          setCurrentHydrationStatus('ready');
          return;
        }
        setCurrentHydrationStatus('error');
      }
    };

    syncFromServer();
    
    return () => {
      isCancelled = true;
    };
  }, [
    activeSession,
    activeOwnerGenerationKey,
    activeOwnerId,
    hydrationAttempt,
    isAuthenticated,
    user?.username,
  ]);

  const assessmentHydratedForActiveOwner = isAssessmentHydratedForOwner(
    assessmentHydration,
    activeOwnerId,
    activeOwnerGenerationKey,
  );
  const assessmentEditingAllowed = canEditAssessment({
    hydrationState: assessmentHydration,
    isAuthenticated,
    ownerGenerationKey: activeOwnerGenerationKey,
    ownerId: activeOwnerId,
  });
  const retryAssessmentHydration = () => {
    if (!activeOwnerId || !activeOwnerGenerationKey) return;
    setAssessmentHydration(createAssessmentHydrationState(
      activeOwnerId,
      'loading',
      activeOwnerGenerationKey,
    ));
    setHydrationAttempt(current => current + 1);
  };

  // Action creators
  const setStartingPoint = (sp) => {
    dispatch({ type: ACTIONS.SET_STARTING_POINT, payload: sp });
  };

  const updatePhase = (phase) => {
    if (phase === null) {
      dispatch({ type: ACTIONS.UPDATE_PHASE, payload: null });
    } else if (validatePhase(phase)) {
      dispatch({ type: ACTIONS.UPDATE_PHASE, payload: phase });
    }
  };
  const persistResponse = async (request) => {
    const { phase, questionId, answer, section } = request;
    const requestIsCurrent = () => (
      saveCoordinatorRef.current.isCurrent(request)
      && apiService.isSessionCurrent(request.session)
    );
    try {
      if (!requestIsCurrent()) {
        return { success: false, stale: true };
      }
      let assessmentId = assessmentIdsRef.current[phase] || state.assessmentData[phase]?.assessmentId;
      if (!assessmentId) {
        const startResult = await apiService.startAssessmentPhase(phase);
        if (!requestIsCurrent()) {
          return { success: false, stale: true };
        }
        if (!startResult.success || !startResult.data?.assessment) {
          return {
            success: false,
            error: startResult.error || "Unable to start assessment",
            status: startResult.status,
            retryAfterSeconds: startResult.retryAfterSeconds,
          };
        }
        assessmentId = startResult.data.assessment.id;
        assessmentIdsRef.current[phase] = assessmentId;
        dispatch({
          type: ACTIONS.BULK_UPDATE_PHASE_DATA,
          payload: { phase, data: { assessmentId, startedAt: new Date().toISOString() } },
        });
      }

      const result = await apiService.saveAssessmentResponse(
        assessmentId,
        buildAssessmentResponseWirePayload({ questionId, answer, section }),
      );
      if (!requestIsCurrent()) {
        return { success: false, stale: true };
      }
      if (!result.success || !result.data?.assessment) {
        return {
          success: false,
          error: result.error || "Unable to save assessment response",
          status: result.status,
          retryAfterSeconds: result.retryAfterSeconds,
        };
      }

      const serverAssessment = result.data.assessment;
      assessmentIdsRef.current[phase] = serverAssessment.id;
      dispatch({
        type: ACTIONS.BULK_UPDATE_PHASE_DATA,
        payload: {
          phase,
          data: buildCanonicalAssessmentPhasePatch(serverAssessment),
        },
      });
      return { success: true };
    } catch (error) {
      console.error(`[AssessmentContext] Error saving response:`, error);
      return {
        success: false,
        error,
        status: error?.status,
        retryAfterSeconds: error?.retryAfterSeconds,
      };
    }
  };

  const queueResponseSave = (request) => {
    return saveCoordinatorRef.current.enqueue(request, persistResponse);
  };

  const updateResponse = (phase, questionId, answer, section = "general") => {
    if (!validatePhase(phase)) return Promise.resolve({ success: false });
    if (
      isAuthenticated
      && !apiService.isSessionCurrent(activeSession)
    ) {
      return Promise.resolve({ success: false, stale: true });
    }
    if (!assessmentEditingAllowed) {
      return Promise.resolve({
        success: false,
        hydrationBlocked: true,
      });
    }
    markPhaseEdited(phase);
    dispatch({ type: ACTIONS.UPDATE_RESPONSE, payload: { phase, questionId, answer, section } });

    if (!isAuthenticated || !user?.id) {
      setSaveStates((current) => ({ ...current, [phase]: { status: "local" } }));
      return Promise.resolve({ success: true, durable: false });
    }

    if (
      saveCoordinatorRef.current.getOwnerId()
      !== activeOwnerGenerationKey
    ) {
      return Promise.resolve({ success: false, stale: true });
    }
    return queueResponseSave({
      phase,
      questionId,
      answer,
      section,
      key: `${section}:${questionId}`,
      session: activeSession,
    });
  };

  const retryFailedSaves = (phase) => {
    return saveCoordinatorRef.current.retry(phase, persistResponse);
  };

  const updateProgress = async (phase, progress) => {
    if (!validatePhase(phase)) return;
    if (!assessmentEditingAllowed) return;
    markPhaseEdited(phase);
    dispatch({
      type: ACTIONS.UPDATE_PROGRESS,
      payload: {
        phase,
        progress,
      }
    });
  };

  const completePhase = async (phase, afterClose = null) => {
    if (!validatePhase(phase)) return;
    if (!assessmentEditingAllowed) {
      return { success: false, hydrationBlocked: true };
    }
    if (
      isAuthenticated
      && saveCoordinatorRef.current.getOwnerId()
        !== activeOwnerGenerationKey
    ) {
      return { success: false, stale: true };
    }
    const completionOwner = captureAssessmentOwnerGeneration(
      saveCoordinatorRef.current,
      activeSession,
      session => apiService.isSessionCurrent(session),
    );
    if (!completionOwner.isCurrent()) {
      return { success: false, stale: true };
    }
    const completionRevision = markPhaseEdited(phase);
    const completionIsCurrent = () => (
      completionOwner.isCurrent()
      && isPhaseEditRevisionCurrent(
        phaseEditRevisionsRef.current,
        phase,
        completionRevision,
      )
    );

    if (saveCoordinatorRef.current.hasOutstanding(phase)) {
      return {
        success: false,
        saveBlocked: true,
        error: saveStates[phase]?.error || 'Assessment responses are not durably saved.',
      };
    }

    if (!isAuthenticated || !user?.id) {
      dispatch({ type: ACTIONS.COMPLETE_PHASE, payload: phase });
      afterClose?.();
      return;
    }

    const assessmentId = assessmentIdsRef.current[phase]
      || state.assessmentData[phase]?.assessmentId;
    if (!assessmentId) {
      phaseSummaryAfterRef.current = null;
      setPhaseSummary({
        phaseId: phase,
        data: null,
        error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
        completionFailed: true,
      });
      return {
        success: false,
        error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
      };
    }

    // If the phase is already marked completed locally, skip the summary panel
    // and just call afterClose (e.g. user clicks Next after auto-complete fires)
    const alreadyCompleted = state.assessmentData[phase]?.completed;

    try {
      const result = await apiService.updateAssessmentProgress(assessmentId, 100, true);
      if (!completionIsCurrent()) {
        return { success: false, stale: true };
      }
      const completionState = resolveCanonicalPhaseCompletion(result);
      if (!completionState.success) {
        phaseSummaryAfterRef.current = null;
        setPhaseSummary({
          phaseId: phase,
          data: null,
          error: completionState.error,
          completionFailed: true,
        });
        return { success: false, error: completionState.error };
      }

      const serverAssessment = completionState.assessment;
      dispatch({
        type: ACTIONS.BULK_UPDATE_PHASE_DATA,
        payload: {
          phase,
          data: buildCanonicalAssessmentPhasePatch(serverAssessment),
        },
      });
      // Notify VentureStateContext to refresh (bridge across provider boundary)
      window.dispatchEvent(new CustomEvent('cp:phase-complete', { detail: { phase } }));

      if (alreadyCompleted) {
        // Phase was already done — just navigate, no panel
        if (completionIsCurrent()) afterClose?.();
        return { success: true };
      }

      // Show the AI phase summary panel (first completion)
      phaseSummaryAfterRef.current = afterClose
        ? {
          callback: afterClose,
          session: completionOwner.session,
          stamp: completionOwner.stamp,
        }
        : null;
      setPhaseSummary({ phaseId: phase, data: null }); // null = loading

      // Phase number map for routing evaluate
      const PHASE_NUMS = {
        self_discovery: 1, idea_discovery: 2, market_research: 3,
        business_pillars: 4, product_concept_testing: 5,
        business_development: 6, business_prototype_testing: 7,
      };
      const phaseNum = PHASE_NUMS[phase] || 1;

      // Collect all current responses from state for routing evaluate
      const allResponses = flattenAssessmentResponses(
        assessmentDataRef.current,
      );

      // Run AI summary and routing evaluate in parallel
      const [summaryRes, routingRes] = await Promise.allSettled([
        apiService.getPhaseAISummary(phase),
        apiService.evaluateRouting(allResponses, phaseNum),
      ]);
      if (!completionIsCurrent()) {
        return { success: false, stale: true };
      }

      const summaryResult = summaryRes.status === 'fulfilled'
        ? summaryRes.value
        : { success: false };
      const summaryState = resolvePhaseSummaryResult(summaryResult);

      const routingData = (routingRes.status === 'fulfilled' && routingRes.value?.success)
        ? routingRes.value.data
        : null;

      setPhaseSummary({
        phaseId: phase,
        ...summaryState,
        routing: routingData,
      });
      return { success: true };
    } catch (error) {
      if (!completionIsCurrent()) {
        return { success: false, stale: true };
      }
      console.error(`[AssessmentContext] Error completing phase:`, error);
      phaseSummaryAfterRef.current = null;
      setPhaseSummary({
        phaseId: phase,
        data: null,
        error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
        completionFailed: true,
      });
      return {
        success: false,
        error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
      };
    }
  };

  const dismissPhaseSummary = () => {
    const after = phaseSummaryAfterRef.current;
    phaseSummaryAfterRef.current = null;
    setPhaseSummary(null);
    runOwnerBoundCallback(
      after,
      saveCoordinatorRef.current,
      session => apiService.isSessionCurrent(session),
    );
  };
  const updateProfile = (profileData) => {
    dispatch({ type: ACTIONS.UPDATE_PROFILE, payload: profileData });
  };
  const saveOpportunity = (opportunity) => {
    dispatch({ type: ACTIONS.SAVE_OPPORTUNITY, payload: opportunity });
  };
  const updateInsights = (phase, insights) => {
    if (validatePhase(phase))
      dispatch({ type: ACTIONS.UPDATE_INSIGHTS, payload: { phase, insights } });
  };
  const updatePhaseData = (phase, data) => {
    if (validatePhase(phase) && assessmentEditingAllowed) {
      markPhaseEdited(phase);
      dispatch({
        type: ACTIONS.BULK_UPDATE_PHASE_DATA,
        payload: { phase, data },
      });
    }
  };

  // ✅ Alias for backward compatibility — prevents "updateAssessmentData is not a function" error
  const updateAssessmentData = (phase, data) => {
    updatePhaseData(phase, data);
  };

  // Archetype (condensed to match your file)
  const generateRecommendations = (archetype) => {
    return {
      businessTypes: ENTREPRENEUR_ARCHETYPES[archetype].examples,
      nextSteps: [
        "Complete the Idea Discovery assessment",
        "Research your target market",
        "Validate your business concept",
        "Develop your business plan",
      ],
      resources: [
        "Industry reports and market research",
        "Networking events and entrepreneur meetups",
        "Online courses and educational content",
        "Mentorship and advisory support",
      ],
    };
  };

  const calculateArchetype = (responses) => {
    const scores = {
      "visionary-builder": 0,
      "practical-problem-solver": 0,
      "lifestyle-freedom-seeker": 0,
      "security-focused-builder": 0,
      "purpose-driven-changemaker": 0,
      "opportunistic-entrepreneur": 0,
    };
    const motivation = responses.motivation?.primaryMotivation;
    const values = responses.values?.topValues || [];
    const vision = responses.vision?.timeHorizon;
    const riskTolerance = responses.motivation?.riskTolerance;
    if (motivation === "transform-world") scores["visionary-builder"] += 3;
    if (motivation === "solve-problems")
      scores["practical-problem-solver"] += 3;
    if (motivation === "lifestyle-freedom")
      scores["lifestyle-freedom-seeker"] += 3;
    if (motivation === "financial-security")
      scores["security-focused-builder"] += 3;
    if (motivation === "social-impact")
      scores["purpose-driven-changemaker"] += 3;
    if (motivation === "seize-opportunities")
      scores["opportunistic-entrepreneur"] += 3;
    if (values.includes("innovation")) scores["visionary-builder"] += 2;
    if (values.includes("helping-others"))
      scores["practical-problem-solver"] += 2;
    if (values.includes("freedom")) scores["lifestyle-freedom-seeker"] += 2;
    if (values.includes("security")) scores["security-focused-builder"] += 2;
    if (values.includes("social-impact"))
      scores["purpose-driven-changemaker"] += 2;
    if (values.includes("profit")) scores["opportunistic-entrepreneur"] += 2;
    if (vision === "long-term") {
      scores["visionary-builder"] += 1;
      scores["security-focused-builder"] += 1;
      scores["purpose-driven-changemaker"] += 1;
    }
    if (vision === "short-term") scores["opportunistic-entrepreneur"] += 2;
    if (riskTolerance === "high") {
      scores["visionary-builder"] += 2;
      scores["opportunistic-entrepreneur"] += 2;
    }
    if (riskTolerance === "low") {
      scores["security-focused-builder"] += 2;
      scores["lifestyle-freedom-seeker"] += 1;
    }
    const topArchetype = Object.entries(scores).reduce((a, b) =>
      scores[a[0]] > scores[b[0]] ? a : b
    )[0];
    const insights = {
      scores,
      topArchetype,
      strengths: ENTREPRENEUR_ARCHETYPES[topArchetype].traits,
      recommendations: generateRecommendations(topArchetype, responses),
    };
    dispatch({
      type: ACTIONS.CALCULATE_ARCHETYPE,
      payload: { archetype: topArchetype, insights },
    });
    return { archetype: topArchetype, insights };
  };

  const ownerStateIsCurrent = (
    saveCoordinatorRef.current.getOwnerId()
    === activeOwnerGenerationKey
  );
  const visibleState = ownerStateIsCurrent ? state : initialState;
  const visibleHydration = (
    assessmentHydration.ownerId === activeOwnerId
    && assessmentHydration.ownerGenerationKey === activeOwnerGenerationKey
  )
    ? assessmentHydration
    : createAssessmentHydrationState(
      activeOwnerId,
      undefined,
      activeOwnerGenerationKey,
    );

  const getPhaseData = (phase) =>
    validatePhase(phase) ? visibleState.assessmentData[phase] || null : null;
  const getAllPhasesCompleted = () =>
    [
      "self_discovery",
      "idea_discovery",
      "market_research",
      "business_pillars",
      "product_concept_testing",
      "business_development",
      "business_prototype_testing",
    ].every((phase) => visibleState.assessmentData[phase]?.completed === true);
  const getOverallProgress = () => {
    const phases = [
      "self_discovery",
      "idea_discovery",
      "market_research",
      "business_pillars",
      "product_concept_testing",
      "business_development",
      "business_prototype_testing",
    ];
    const total = phases.reduce(
      (sum, phase) => sum + (visibleState.assessmentData[phase]?.progress || 0),
      0
    );
    return Math.round(total / phases.length);
  };

  const resetAssessment = () => {
    // Backend will handle data persistence - no localStorage cleanup needed
    clearSaveTracking(activeOwnerGenerationKey);
    phaseSummaryAfterRef.current = null;
    setPhaseSummary(null);
    return dispatch({ type: ACTIONS.RESET_ASSESSMENT });
  };

  const value = {
    ...visibleState,
    updatePhase,
    updateResponse,
    updateProgress,
    completePhase,
    updateProfile,
    calculateArchetype,
    saveOpportunity,
    updateInsights,
    updatePhaseData,
    updateAssessmentData, // ✅ alias penting
    resetAssessment,
    getPhaseData,
    getAllPhasesCompleted,
    getOverallProgress,
    validatePhase,
    saveStates: ownerStateIsCurrent ? saveStates : {},
    retryFailedSaves,
    phaseSummary: ownerStateIsCurrent ? phaseSummary : null,
    dismissPhaseSummary,
    assessmentHydration: visibleHydration,
    assessmentHydratedForActiveOwner,
    retryAssessmentHydration,
    // Adaptive features
    setStartingPoint,
    adaptiveEngine,
    processQuestionsWithAdaptiveLogic: (questions, _phase) => {
      const allResponses = {};
      Object.values(visibleState.assessmentData).forEach(phData => {
        Object.values(phData.responses || {}).forEach(sectionMap => {
          if (typeof sectionMap === 'object' && sectionMap !== null) Object.assign(allResponses, sectionMap);
        });
      });
      try {
        return adaptiveEngine.processQuestions(
          questions,
          allResponses,
          visibleState.adaptiveProfile,
        );
      } catch (_) { return questions; }
    },
    getSkippedQuestions: (questions) => {
      const allResponses = {};
      Object.values(visibleState.assessmentData).forEach(phData => {
        Object.values(phData.responses || {}).forEach(sectionMap => {
          if (typeof sectionMap === 'object' && sectionMap !== null) Object.assign(allResponses, sectionMap);
        });
      });
      try {
        return questions.filter(q => adaptiveEngine.skipLogicEngine.shouldSkipQuestion(q.id, allResponses));
      } catch (_) { return []; }
    },
    getUserProfileType: () => visibleState.adaptiveProfile.profileType,
    getProfileConfidence: () => visibleState.adaptiveProfile.profileConfidence,
    isProfileDetected: () => !!visibleState.adaptiveProfile.profileType,
    getAdaptivePath: () => {
      const pt = visibleState.adaptiveProfile.profileType;
      return pt ? ASSESSMENT_PATHS[pt] : null;
    },
  };

  return (
    <AssessmentContext.Provider value={value}>
      {children}
    </AssessmentContext.Provider>
  );
}

export function useAssessment() {
  const context = useContext(AssessmentContext);
  if (!context)
    throw new Error("useAssessment must be used within an AssessmentProvider");
  return context;
}

export default AssessmentContext;
