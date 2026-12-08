/**
 * Adaptive Assessment Engine for Changepreneurship Platform
 * Implements intelligent question consolidation, pre-population logic, and personalized assessment paths
 */

// User Profile Types for Adaptive Routing
export const USER_PROFILE_TYPES = {
  BEGINNER_ENTREPRENEUR: 'beginner_entrepreneur',
  EXPERIENCED_PROFESSIONAL: 'experienced_professional', 
  SERIAL_ENTREPRENEUR: 'serial_entrepreneur',
  INDUSTRY_SPECIALIST: 'industry_specialist',
  CREATIVE_INNOVATOR: 'creative_innovator'
}

// Assessment Path Configurations
export const ASSESSMENT_PATHS = {
  [USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR]: {
    name: 'Comprehensive Education Track',
    description: 'Complete assessment with detailed explanations and educational content',
    estimatedTime: '3-4 hours',
    questionCount: 500,
    skipQuestions: [
      'advanced_financial_modeling',
      'complex_market_analysis',
      'scaling_strategies',
      'investor_readiness'
    ],
    addQuestions: [
      'basic_business_concepts',
      'entrepreneurship_fundamentals',
      'risk_education',
      'business_terminology'
    ],
    explanationLevel: 'detailed',
    educationalContent: true
  },
  
  [USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL]: {
    name: 'Accelerated Assessment Track',
    description: 'Focused assessment for professionals with leadership experience',
    estimatedTime: '45-60 minutes',
    questionCount: 200,
    skipQuestions: [
      'basic_leadership',
      'fundamental_business_concepts',
      'work_experience_basics',
      'professional_skills_intro'
    ],
    focusAreas: [
      'strategic_thinking',
      'market_opportunity',
      'execution_planning',
      'team_building'
    ],
    explanationLevel: 'concise',
    educationalContent: false
  },
  
  [USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR]: {
    name: 'Expert Validation Track',
    description: 'Rapid assessment focusing on advanced strategies and scaling',
    estimatedTime: '20-30 minutes',
    questionCount: 100,
    skipQuestions: [
      'entrepreneurship_basics',
      'risk_tolerance_intro',
      'business_fundamentals',
      'basic_market_research'
    ],
    focusAreas: [
      'scaling_strategies',
      'advanced_market_dynamics',
      'investor_readiness',
      'portfolio_management'
    ],
    explanationLevel: 'minimal',
    educationalContent: false
  },
  
  [USER_PROFILE_TYPES.INDUSTRY_SPECIALIST]: {
    name: 'Industry-Focused Track',
    description: 'Specialized assessment leveraging deep industry knowledge',
    estimatedTime: '30-45 minutes',
    questionCount: 150,
    prePopulate: [
      'market_knowledge',
      'competitive_landscape',
      'industry_trends',
      'regulatory_environment'
    ],
    focusAreas: [
      'business_model_innovation',
      'market_disruption_potential',
      'industry_transformation'
    ],
    explanationLevel: 'technical',
    educationalContent: false
  },
  
  [USER_PROFILE_TYPES.CREATIVE_INNOVATOR]: {
    name: 'Innovation Track',
    description: 'Creative-focused assessment emphasizing product development',
    estimatedTime: '60-90 minutes',
    questionCount: 250,
    focusAreas: [
      'product_development',
      'design_thinking',
      'user_experience',
      'creative_process'
    ],
    addQuestions: [
      'creative_methodology',
      'innovation_process',
      'design_validation',
      'user_research'
    ],
    explanationLevel: 'visual',
    educationalContent: true
  }
}

// Pre-population Rules Engine (canonical Phase 1-7 IDs; non-overwriting)
export class PrePopulationEngine {
  static rules = [
    {
      target: 'problem-experiences',
      sources: ['idea_description'],
      logic: (sources) => String(sources.idea_description || '').trim(),
      confidence: 0.9,
    },
    {
      target: 'target-customer',
      sources: ['target_user_description'],
      logic: (sources) => String(sources.target_user_description || '').trim(),
      confidence: 0.9,
    },
    {
      target: 'value-proposition',
      sources: ['value_proposition'],
      logic: (sources) => String(sources.value_proposition || '').trim(),
      confidence: 0.85,
    },
    {
      target: 'primary-persona',
      sources: ['target-customer'],
      logic: (sources) => String(sources['target-customer'] || '').trim(),
      confidence: 0.9,
    },
    {
      target: 'competitive-advantage',
      sources: ['value-proposition'],
      logic: (sources) => String(sources['value-proposition'] || '').trim(),
      confidence: 0.8,
    },
    {
      target: 'validation-methods',
      sources: ['falsification_criteria'],
      logic: (sources) => String(sources.falsification_criteria || '').trim(),
      confidence: 0.8,
    },
    {
      target: 'pct-s1-2',
      sources: ['segment-priority'],
      logic: (sources) => String(sources['segment-priority'] || '').trim(),
      confidence: 0.85,
    },
    {
      target: 'pct-s1-3',
      sources: ['unique-selling-proposition'],
      logic: (sources) => String(sources['unique-selling-proposition'] || '').trim(),
      confidence: 0.9,
    },
    {
      target: 'bd-s2-1',
      sources: ['revenue-model'],
      logic: (sources) => String(sources['revenue-model'] || '').trim(),
      confidence: 0.85,
    },
  ]
  
  static applyPrePopulation(responses, targetQuestion) {
    const rule = this.rules.find(r => r.target === targetQuestion)
    if (!rule) return null
    
    const sourceValues = {}
    let hasAllSources = true
    
    for (const source of rule.sources) {
      const value = this.getNestedValue(responses, source)
      if (value === undefined || value === null || value === '') {
        hasAllSources = false
        break
      }
      sourceValues[source] = value
    }
    
    if (!hasAllSources) return null
    
    try {
      const result = rule.logic(sourceValues)
      return {
        value: result,
        confidence: rule.confidence,
        sources: rule.sources
      }
    } catch (error) {
      console.warn(`Pre-population failed for ${targetQuestion}:`, error)
      return null
    }
  }
  
  static getNestedValue(obj, path) {
    return path.split('.').reduce((current, key) => {
      return current && current[key] !== undefined ? current[key] : undefined
    }, obj)
  }
}

// Skip Logic Engine (canonical sub-question conditions; never skips core phases)
export class SkipLogicEngine {
  static rules = [
    {
      condition: (responses) => responses['pt-s1-1'] === 'none',
      skipQuestions: ['pt-s1-2'],
    },
  ]
  
  static shouldSkipQuestion(questionId, responses) {
    return this.rules.some(rule => {
      try {
        return rule.condition(responses) && rule.skipQuestions.includes(questionId)
      } catch (error) {
        console.warn(`Skip logic evaluation failed for ${questionId}:`, error)
        return false
      }
    })
  }
  
  static getSkippedQuestions(responses) {
    const skipped = []
    this.rules.forEach(rule => {
      try {
        if (rule.condition(responses)) {
          skipped.push(...rule.skipQuestions)
        }
      } catch (error) {
        console.warn('Skip logic evaluation failed:', error)
      }
    })
    return [...new Set(skipped)] // Remove duplicates
  }
}

// User Profile Detection Engine (aligned with canonical Phase 1-3 responses)
export class UserProfileDetector {
  static detectProfile(responses) {
    const scores = {
      [USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR]: 0,
      [USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL]: 0,
      [USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR]: 0,
      [USER_PROFILE_TYPES.INDUSTRY_SPECIALIST]: 0,
      [USER_PROFILE_TYPES.CREATIVE_INNOVATOR]: 0
    }

    const expYears = parseInt(responses.relevant_experience_years, 10) || 0
    const skillLevel = parseInt(responses.domain_skill_level, 10) || 0
    const executedBefore = responses.execution_history === true || responses.execution_history === 'yes'
    const hasSpoken = responses.has_spoken_to_users === 'yes_multiple' || responses.has_spoken_to_users === 'yes_briefly'
    const hasPaying = responses.paying_customers_exist === true

    if (executedBefore && hasPaying) {
      scores[USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR] += 5
    } else if (executedBefore) {
      scores[USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR] += 3
    }

    if (expYears >= 7 && skillLevel >= 4) {
      scores[USER_PROFILE_TYPES.INDUSTRY_SPECIALIST] += 5
    } else if (expYears >= 4 || skillLevel >= 3) {
      scores[USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL] += 4
    }

    if (responses.using_nocode_tools === true || (responses['value-proposition'] && String(responses['value-proposition']).length > 40)) {
      scores[USER_PROFILE_TYPES.CREATIVE_INNOVATOR] += hasSpoken ? 4 : 3
    }

    if (!executedBefore && expYears < 3 && skillLevel <= 2) {
      scores[USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR] += 4
    } else if (scores[USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL] === 0 && scores[USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR] === 0 && scores[USER_PROFILE_TYPES.INDUSTRY_SPECIALIST] === 0) {
      scores[USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR] += 2
    }

    const topProfile = Object.entries(scores).reduce((a, b) =>
      scores[a[0]] >= scores[b[0]] ? a : b
    )[0]

    return {
      profileType: topProfile,
      confidence: Math.min(1, Math.max(...Object.values(scores)) / 6),
      scores,
      path: ASSESSMENT_PATHS[topProfile]
    }
  }
}

// Question Priority Engine (preserving canonical order; tagging critical QIDs)
export class QuestionPriorityEngine {
  static priorities = {
    'problem-experiences': 1,
    'target-customer': 1,
    'value-proposition': 1,
    'sector_family': 1,
    'problem-type': 1,
    'primary-persona': 1,
    'competitor-identification': 1,
    'target-segments': 1,
    'segment-priority': 1,
    'value-proposition-canvas': 1,
    'revenue-model': 1,
    'financial-projections': 1,
    'pct-s1-1': 1,
    'pct-s1-2': 1,
    'pct-s2-2': 1,
    'pct-s3-2': 1,
    'bd-s1-1': 1,
    'bd-s1-2': 1,
    'bd-s2-1': 1,
    'bd-s3-1': 1,
    'bd-s4-1': 1,
    'pt-s1-1': 1,
    'pt-s2-1': 1,
    'pt-s3-1': 1,
    'pt-s4-1': 1,
    'pt-s5-1': 1,
  }

  static getQuestionPriority(questionId) {
    return this.priorities[questionId] || 2
  }

  static sortQuestionsByPriority(questions) {
    // Preserve logical section question ordering when ties occur
    return [...questions].sort((a, b) => this.getQuestionPriority(a.id) - this.getQuestionPriority(b.id))
  }

  static filterQuestionsByPriority(questions) {
    // Never silently drop required canonical phase questions
    return [...questions]
  }
}

// Main Adaptive Assessment Engine
export class AdaptiveAssessmentEngine {
  constructor() {
    this.prePopulationEngine = PrePopulationEngine
    this.skipLogicEngine = SkipLogicEngine
    this.profileDetector = UserProfileDetector
    this.priorityEngine = QuestionPriorityEngine
  }
  
  // Get personalized assessment path for user
  getPersonalizedPath(responses) {
    const profile = this.profileDetector.detectProfile(responses)
    return profile
  }
  
  // Process questions for adaptive assessment
  processQuestions(questions, responses, userProfile) {
    let processedQuestions = [...questions]
    
    // Apply skip logic
    processedQuestions = processedQuestions.filter(q => 
      !this.skipLogicEngine.shouldSkipQuestion(q.id, responses)
    )
    
    // Apply priority filtering based on user profile
    if (userProfile && userProfile.path) {
      const maxPriority = userProfile.path.questionCount <= 150 ? 2 : 3
      processedQuestions = this.priorityEngine.filterQuestionsByPriority(
        processedQuestions, 
        maxPriority
      )
    }
    
    // Sort by priority
    processedQuestions = this.priorityEngine.sortQuestionsByPriority(processedQuestions)
    
    // Apply pre-population
    processedQuestions = processedQuestions.map(q => {
      const prePopulated = this.prePopulationEngine.applyPrePopulation(responses, q.id)
      if (prePopulated) {
        return {
          ...q,
          prePopulated: prePopulated.value,
          prePopulationConfidence: prePopulated.confidence,
          prePopulationSources: prePopulated.sources
        }
      }
      return q
    })
    
    return processedQuestions
  }
  
  // Calculate assessment progress with adaptive logic
  calculateAdaptiveProgress(responses, totalQuestions, _userProfile) {
    const skippedQuestions = this.skipLogicEngine.getSkippedQuestions(responses)
    const effectiveTotal = totalQuestions - skippedQuestions.length
    const answeredQuestions = Object.keys(responses).length
    
    return Math.min(100, Math.round((answeredQuestions / effectiveTotal) * 100))
  }
  
  // Get next recommended question
  getNextQuestion(questions, responses, userProfile) {
    const processedQuestions = this.processQuestions(questions, responses, userProfile)
    const unansweredQuestions = processedQuestions.filter(q => 
      !responses[q.id] && !q.prePopulated
    )
    
    return unansweredQuestions.length > 0 ? unansweredQuestions[0] : null
  }
  
  // Generate assessment summary with adaptive insights
  generateAssessmentSummary(responses, userProfile) {
    const skippedQuestions = this.skipLogicEngine.getSkippedQuestions(responses)
    const prePopulatedCount = Object.keys(responses).filter(key => 
      this.prePopulationEngine.applyPrePopulation(responses, key)
    ).length
    
    return {
      userProfile: userProfile,
      totalResponses: Object.keys(responses).length,
      skippedQuestions: skippedQuestions.length,
      prePopulatedAnswers: prePopulatedCount,
      timeEstimate: userProfile?.path?.estimatedTime || 'Unknown',
      completionPercentage: this.calculateAdaptiveProgress(responses, 500, userProfile),
      recommendations: this.generatePersonalizedRecommendations(responses, userProfile)
    }
  }
  
  // Generate personalized recommendations
  generatePersonalizedRecommendations(responses, userProfile) {
    const recommendations = []
    
    if (userProfile?.profileType === USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR) {
      recommendations.push(
        'Consider taking an entrepreneurship course to build foundational knowledge',
        'Start with a small, low-risk business idea to gain experience',
        'Find a mentor or join an entrepreneur support group'
      )
    } else if (userProfile?.profileType === USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL) {
      recommendations.push(
        'Leverage your professional network for business opportunities',
        'Consider consulting in your area of expertise as a starting point',
        'Focus on market validation before leaving your current role'
      )
    } else if (userProfile?.profileType === USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR) {
      recommendations.push(
        'Explore opportunities for scaling or portfolio expansion',
        'Consider angel investing or mentoring other entrepreneurs',
        'Focus on systems and processes for efficient business management'
      )
    }
    
    return recommendations
  }
}

export default AdaptiveAssessmentEngine

