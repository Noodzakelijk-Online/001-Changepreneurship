// Comprehensive Question Bank for Changepreneurship Assessment
// This file contains all question data for the complete 7-part assessment framework

export const SELF_DISCOVERY_QUESTIONS = {
  motivation: {
    id: 'motivation',
    code: 1,
    order: 1,
    title: 'Motivation & Drive',
    questions: [
      {
        id: 'primary-motivation',
        code: 1,
        order: 1,
        question: 'What is the main reason you want to start your own business?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'transform-world', label: 'Create something that changes the world', description: 'Build transformative solutions for the future' },
          { value: 'solve-problems', label: 'Solve real problems I see everywhere', description: 'Fix immediate problems with practical solutions' },
          { value: 'lifestyle-freedom', label: 'Have the lifestyle and freedom I want', description: 'Personal freedom and lifestyle alignment' },
          { value: 'financial-security', label: 'Build financial security for my family', description: 'Stable income and asset building' },
          { value: 'social-impact', label: 'Make a positive difference in the world', description: 'Social or environmental impact' },
          { value: 'seize-opportunities', label: 'Capture market opportunities I see', description: 'Seize opportunities for profit' }
        ]
      },
      {
        id: 'success-vision',
        code: 2,
        order: 2,
        question: 'When you imagine your business being successful, what does that look like?',
        type: 'textarea',
        required: true,
        placeholder: 'Describe your vision of success in detail...',
        helpText: 'Think about team size, daily life, impact, working hours, and what success means to you personally.'
      },
      {
        id: 'risk-tolerance',
        code: 3,
        order: 3,
        question: 'How comfortable are you with taking risks?',
        type: 'scale',
        required: true,
        scaleRange: { min: 1, max: 10 },
        scaleLabels: { min: 'Very Risk-Averse', max: 'High Risk Tolerance' },
        helpText: 'Consider both financial and personal risks involved in starting a business.'
      },
      {
        id: 'entrepreneurial-drive',
        code: 4,
        order: 4,
        question: 'What drives you to consider entrepreneurship over traditional employment?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'autonomy', label: 'Need for autonomy and control', description: 'Want to be my own boss' },
          { value: 'creativity', label: 'Creative expression and innovation', description: 'Build something new and unique' },
          { value: 'impact', label: 'Desire to make a bigger impact', description: 'Create meaningful change' },
          { value: 'financial', label: 'Financial independence and wealth', description: 'Build significant wealth' },
          { value: 'flexibility', label: 'Work-life balance and flexibility', description: 'Control my schedule and location' },
          { value: 'legacy', label: 'Building a lasting legacy', description: 'Create something that outlasts me' }
        ]
      },
      {
        id: 'failure-perspective',
        code: 5,
        order: 5,
        question: 'How do you view the possibility of business failure?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'learning', label: 'Learning opportunity and stepping stone', description: 'Failure teaches valuable lessons' },
          { value: 'acceptable-risk', label: 'Acceptable risk for potential rewards', description: 'Worth the risk for success' },
          { value: 'concerning', label: 'Concerning but manageable', description: 'Worried but can handle it' },
          { value: 'devastating', label: 'Potentially devastating outcome', description: 'Would be very difficult to recover' }
        ]
      }
    ]
  },

  'life-impact': {
    id: 'life-impact',
    code: 2,
    order: 2,
    title: 'Life Impact & Support',
    questions: [
      {
        id: 'life-satisfaction',
        code: 1,
        order: 1,
        question: 'Rate your current satisfaction in different life areas',
        type: 'multiple-scale',
        required: true,
        areas: ['Health', 'Money', 'Family', 'Friends', 'Career', 'Growth', 'Recreation', 'Environment'],
        scaleRange: { min: 1, max: 10 }
      },
      {
        id: 'time-commitment',
        code: 2,
        order: 2,
        question: 'How many hours per week are you willing to dedicate to building your business?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: '10-20', label: '10-20 hours (side project)', description: 'Part-time while keeping current job' },
          { value: '20-40', label: '20-40 hours (significant commitment)', description: 'Major time investment' },
          { value: '40-60', label: '40-60 hours (full-time focus)', description: 'Primary focus and dedication' },
          { value: '60+', label: '60+ hours (all-in commitment)', description: 'Complete dedication to success' }
        ]
      },
      {
        id: 'family-support',
        code: 3,
        order: 3,
        question: 'How supportive is your family/partner of your entrepreneurial goals?',
        type: 'scale',
        required: true,
        scaleRange: { min: 1, max: 10 },
        scaleLabels: { min: 'Not Supportive', max: 'Very Supportive' },
        helpText: 'Consider emotional, financial, and practical support from those closest to you.'
      },
      {
        id: 'stress-management',
        code: 4,
        order: 4,
        question: 'How do you typically handle high-stress situations?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'thrive', label: 'I thrive under pressure', description: 'Stress motivates and energizes me' },
          { value: 'manage-well', label: 'I manage stress effectively', description: 'Have good coping strategies' },
          { value: 'struggle-sometimes', label: 'I struggle sometimes but cope', description: 'Can be challenging but manageable' },
          { value: 'avoid-stress', label: 'I prefer to avoid stressful situations', description: 'Stress negatively impacts my performance' }
        ]
      },
      {
        id: 'work-life-balance',
        code: 5,
        order: 5,
        question: 'What does ideal work-life balance look like for you?',
        type: 'textarea',
        required: true,
        placeholder: 'Describe your ideal balance between work and personal life...',
        helpText: 'Consider family time, hobbies, health, and personal relationships.'
      }
    ]
  },

  values: {
    id: 'values',
    code: 3,
    order: 3,
    title: 'Values & Ethics',
    questions: [
      {
        id: 'top-values',
        code: 1,
        order: 1,
        question: 'Rank these values in order of importance to you',
        type: 'ranking',
        required: true,
        options: [
          { value: 'financial-success', label: 'Financial Success' },
          { value: 'personal-freedom', label: 'Personal Freedom' },
          { value: 'family-time', label: 'Family Time' },
          { value: 'making-difference', label: 'Making a Difference' },
          { value: 'recognition', label: 'Recognition' },
          { value: 'learning', label: 'Learning' },
          { value: 'security', label: 'Security' },
          { value: 'adventure', label: 'Adventure' }
        ]
      },
      {
        id: 'ethical-standards',
        code: 2,
        order: 2,
        question: 'How important are ethical business practices to you?',
        type: 'scale',
        required: true,
        scaleRange: { min: 1, max: 10 },
        scaleLabels: { min: 'Not Important', max: 'Extremely Important' },
        helpText: 'Consider environmental responsibility, fair treatment of employees, and honest business practices.'
      },
      {
        id: 'decision-making-style',
        code: 3,
        order: 3,
        question: 'How do you prefer to make important decisions?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'data-driven', label: 'Based on data and analysis', description: 'Research thoroughly before deciding' },
          { value: 'intuitive', label: 'Trust my gut instincts', description: 'Rely on intuition and experience' },
          { value: 'collaborative', label: 'Seek input from others', description: 'Consult with advisors and team' },
          { value: 'quick-decisive', label: 'Make quick, decisive choices', description: 'Decide fast and adjust as needed' }
        ]
      },
      {
        id: 'money-motivation',
        code: 4,
        order: 4,
        question: 'What role does money play in your motivation to start a business?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'primary', label: 'Primary motivator', description: 'Financial success is the main goal' },
          { value: 'important', label: 'Important but not primary', description: 'Necessary for other goals' },
          { value: 'secondary', label: 'Secondary consideration', description: 'Nice to have but not essential' },
          { value: 'minimal', label: 'Minimal importance', description: 'Not a significant factor' }
        ]
      }
    ]
  },

  vision: {
    id: 'vision',
    code: 4,
    order: 4,
    title: 'Vision & Impact',
    questions: [
      {
        id: 'ten-year-vision',
        code: 1,
        order: 1,
        question: 'Describe your ideal life 10 years from now',
        type: 'textarea',
        required: true,
        placeholder: 'Paint a detailed picture of your future self...',
        helpText: 'Include your age, how you feel, your identity, contributions, achievements, and relationships.'
      },
      {
        id: 'business-size-preference',
        code: 2,
        order: 2,
        question: 'What size business do you envision building?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'solo', label: 'Solo business (just me)', description: 'Freelancer or consultant model' },
          { value: 'small-team', label: 'Small team (2-10 people)', description: 'Boutique or specialized service' },
          { value: 'medium', label: 'Medium business (10-50 people)', description: 'Regional or niche market leader' },
          { value: 'large', label: 'Large company (50+ people)', description: 'Significant market presence' },
          { value: 'enterprise', label: 'Enterprise/Corporation', description: 'Major industry player' }
        ]
      },
      {
        id: 'impact-scope',
        code: 3,
        order: 3,
        question: 'What scope of impact do you want your business to have?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'local', label: 'Local community impact', description: 'Serve my immediate community' },
          { value: 'regional', label: 'Regional or state-wide impact', description: 'Broader geographic reach' },
          { value: 'national', label: 'National market presence', description: 'Country-wide influence' },
          { value: 'global', label: 'Global reach and impact', description: 'International presence' },
          { value: 'industry', label: 'Transform an entire industry', description: 'Revolutionary change' }
        ]
      },
      {
        id: 'legacy-importance',
        code: 4,
        order: 4,
        question: 'How important is leaving a lasting legacy through your business?',
        type: 'scale',
        required: true,
        scaleRange: { min: 1, max: 10 },
        scaleLabels: { min: 'Not Important', max: 'Extremely Important' },
        helpText: 'Consider whether you want your business to outlast you and create lasting change.'
      }
    ]
  },

  confidence: {
    id: 'confidence',
    code: 5,
    order: 5,
    title: 'Confidence & Skills',
    questions: [
      {
        id: 'vision-confidence',
        code: 1,
        order: 1,
        question: 'How confident are you that you can achieve your 10-year vision?',
        type: 'scale',
        required: true,
        scaleRange: { min: 1, max: 10 },
        scaleLabels: { min: 'Not Confident', max: 'Very Confident' }
      },
      {
        id: 'skill-confidence',
        code: 2,
        order: 2,
        question: 'Rate your confidence in these key entrepreneurial skills',
        type: 'multiple-scale',
        required: true,
        areas: ['Leadership', 'Sales', 'Marketing', 'Finance', 'Strategy', 'Operations', 'Technology', 'Networking'],
        scaleRange: { min: 1, max: 10 }
      },
      {
        id: 'learning-approach',
        code: 3,
        order: 3,
        question: 'How do you prefer to learn new skills needed for your business?',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'self-taught', label: 'Self-taught through research', description: 'Books, online courses, trial and error' },
          { value: 'mentorship', label: 'Mentorship and coaching', description: 'Learn from experienced entrepreneurs' },
          { value: 'formal-education', label: 'Formal education and training', description: 'Courses, certifications, degrees' },
          { value: 'hands-on', label: 'Hands-on experience', description: 'Learn by doing and making mistakes' }
        ]
      },
      {
        id: 'obstacle-handling',
        code: 4,
        order: 4,
        question: 'When you encounter major obstacles, you typically:',
        type: 'multiple-choice',
        required: true,
        options: [
          { value: 'persist', label: 'Persist until I find a solution', description: 'Never give up, keep trying' },
          { value: 'adapt', label: 'Adapt my approach and pivot', description: 'Flexible and willing to change' },
          { value: 'seek-help', label: 'Seek help and advice', description: 'Leverage others\' expertise' },
          { value: 'step-back', label: 'Step back and reassess', description: 'Take time to think strategically' }
        ]
      }
    ]
  }
};

export const SELF_DISCOVERY_NAVIGATION = {
  id: 'self_discovery',
  code: 1,
  order: 1,
  title: 'Self Discovery',
  tabs: [
    {
      id: 'assessment',
      code: 1,
      order: 1,
      title: 'Assessment',
      sectionIds: ['motivation', 'life-impact', 'values', 'vision', 'confidence'],
    },
  ],
};

export const IDEA_DISCOVERY_QUESTIONS = {
  'core-alignment': [
    {
      id: 'business-idea-clarity',
      question: 'How clear is your business idea right now?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'very-clear', label: 'Very clear and specific', description: 'I know exactly what I want to build' },
        { value: 'somewhat-clear', label: 'Somewhat clear with details to work out', description: 'General direction but need specifics' },
        { value: 'general-direction', label: 'General direction only', description: 'Know the industry or problem area' },
        { value: 'exploring', label: 'Still exploring options', description: 'Considering multiple possibilities' },
        { value: 'no-idea', label: 'No specific idea yet', description: 'Starting from scratch' }
      ]
    },
    {
      id: 'idea-description',
      question: 'Describe your current business idea (or the type of business you\'re considering)',
      type: 'textarea',
      required: false,
      placeholder: 'Describe your business concept, target market, and value proposition...',
      helpText: 'If you don\'t have a specific idea yet, describe the industry or problem area you\'re interested in.'
    },
    {
      id: 'passion-alignment',
      question: 'How passionate are you about this business idea/area?',
      type: 'scale',
      required: true,
      scaleRange: { min: 1, max: 10 },
      scaleLabels: { min: 'Not Passionate', max: 'Extremely Passionate' },
      helpText: 'Consider whether you could work on this for years without losing interest.'
    },
    {
      id: 'problem-understanding',
      question: 'How well do you understand the problem your business would solve?',
      type: 'scale',
      required: true,
      scaleRange: { min: 1, max: 10 },
      scaleLabels: { min: 'Poor Understanding', max: 'Deep Understanding' },
      helpText: 'Consider your knowledge of customer pain points and current solutions.'
    }
  ],

  'skills-assessment': [
    {
      id: 'relevant-skills',
      question: 'Rate your current skill level in areas relevant to your business idea',
      type: 'multiple-scale',
      required: true,
      areas: ['Industry Knowledge', 'Technical Skills', 'Business Skills', 'Marketing', 'Sales', 'Finance'],
      scaleRange: { min: 1, max: 10 }
    },
    {
      id: 'skill-gaps',
      question: 'What are the biggest skill gaps you need to address?',
      type: 'textarea',
      required: true,
      placeholder: 'List the key skills you need to develop or hire for...',
      helpText: 'Be honest about areas where you lack expertise.'
    },
    {
      id: 'learning-timeline',
      question: 'How quickly can you learn or acquire the skills you need?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: '1-3-months', label: '1-3 months', description: 'Quick learner with relevant background' },
        { value: '3-6-months', label: '3-6 months', description: 'Moderate learning curve' },
        { value: '6-12-months', label: '6-12 months', description: 'Significant learning required' },
        { value: '1-2-years', label: '1-2 years', description: 'Major skill development needed' },
        { value: 'hire-others', label: 'Better to hire others', description: 'Focus on my strengths' }
      ]
    }
  ],

  'problem-identification': [
    {
      id: 'target-customer',
      question: 'Who is your target customer?',
      type: 'textarea',
      required: true,
      placeholder: 'Describe your ideal customer in detail...',
      helpText: 'Include demographics, psychographics, behaviors, and specific characteristics.'
    },
    {
      id: 'customer-pain-points',
      question: 'What specific problems do your target customers face?',
      type: 'textarea',
      required: true,
      placeholder: 'List the main pain points and challenges...',
      helpText: 'Focus on problems that are frequent, urgent, and expensive to ignore.'
    },
    {
      id: 'current-solutions',
      question: 'How do customers currently solve these problems?',
      type: 'textarea',
      required: true,
      placeholder: 'Describe existing solutions and their limitations...',
      helpText: 'Include competitors, workarounds, and why current solutions are inadequate.'
    },
    {
      id: 'solution-uniqueness',
      question: 'What makes your solution different or better?',
      type: 'textarea',
      required: true,
      placeholder: 'Explain your unique value proposition...',
      helpText: 'Focus on specific advantages over existing solutions.'
    }
  ],

  'market-promise': [
    {
      id: 'market-size',
      question: 'How large is your target market?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'niche', label: 'Niche market (thousands)', description: 'Specialized, small but profitable' },
        { value: 'medium', label: 'Medium market (hundreds of thousands)', description: 'Regional or segment focus' },
        { value: 'large', label: 'Large market (millions)', description: 'Broad market appeal' },
        { value: 'massive', label: 'Massive market (tens of millions+)', description: 'Global or universal need' },
        { value: 'unknown', label: 'Unknown/need to research', description: 'Haven\'t determined market size yet' }
      ]
    },
    {
      id: 'market-growth',
      question: 'Is your target market growing, stable, or declining?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'rapid-growth', label: 'Rapid growth (10%+ annually)', description: 'Emerging or hot market' },
        { value: 'steady-growth', label: 'Steady growth (3-10% annually)', description: 'Healthy, expanding market' },
        { value: 'stable', label: 'Stable (0-3% growth)', description: 'Mature, consistent market' },
        { value: 'declining', label: 'Declining', description: 'Shrinking market' },
        { value: 'unknown', label: 'Unknown/need to research', description: 'Haven\'t analyzed market trends' }
      ]
    },
    {
      id: 'revenue-potential',
      question: 'What revenue potential do you see for your business?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'lifestyle', label: 'Lifestyle business ($50K-$200K annually)', description: 'Comfortable living for founder' },
        { value: 'small-business', label: 'Small business ($200K-$1M annually)', description: 'Support small team' },
        { value: 'growth-business', label: 'Growth business ($1M-$10M annually)', description: 'Significant market presence' },
        { value: 'large-business', label: 'Large business ($10M+ annually)', description: 'Major market player' },
        { value: 'unknown', label: 'Unknown/need to research', description: 'Haven\'t estimated revenue potential' }
      ]
    }
  ],

  'opportunity-scoring': [
    {
      id: 'timing-assessment',
      question: 'How would you rate the timing for this business opportunity?',
      type: 'scale',
      required: true,
      scaleRange: { min: 1, max: 10 },
      scaleLabels: { min: 'Poor Timing', max: 'Perfect Timing' },
      helpText: 'Consider market trends, technology readiness, and economic conditions.'
    },
    {
      id: 'competition-level',
      question: 'How competitive is this market?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'low', label: 'Low competition', description: 'Few or weak competitors' },
        { value: 'moderate', label: 'Moderate competition', description: 'Some established players' },
        { value: 'high', label: 'High competition', description: 'Many strong competitors' },
        { value: 'intense', label: 'Intense competition', description: 'Saturated market with major players' },
        { value: 'unknown', label: 'Unknown/need to research', description: 'Haven\'t analyzed competition yet' }
      ]
    },
    {
      id: 'barriers-to-entry',
      question: 'What are the main barriers to entering this market?',
      type: 'textarea',
      required: true,
      placeholder: 'List regulatory, financial, technical, or other barriers...',
      helpText: 'Consider capital requirements, regulations, technology needs, and competitive advantages.'
    },
    {
      id: 'success-probability',
      question: 'How would you rate the probability of success for this business idea?',
      type: 'scale',
      required: true,
      scaleRange: { min: 1, max: 10 },
      scaleLabels: { min: 'Low Probability', max: 'High Probability' },
      helpText: 'Consider all factors: market, competition, your skills, timing, and resources.'
    }
  ]
}

// Additional question banks for other assessment phases would go here
// MARKET_RESEARCH_QUESTIONS, BUSINESS_PILLARS_QUESTIONS, etc.

export const MARKET_RESEARCH_QUESTIONS = {
  'customer-validation': [
    {
      id: 'customer-interviews',
      question: 'Have you conducted interviews with potential customers?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'many', label: 'Yes, many (20+ interviews)', description: 'Extensive customer research' },
        { value: 'some', label: 'Yes, some (5-20 interviews)', description: 'Good initial validation' },
        { value: 'few', label: 'Yes, a few (1-5 interviews)', description: 'Limited customer input' },
        { value: 'none', label: 'No, not yet', description: 'Haven\'t started customer research' }
      ]
    },
    {
      id: 'customer-feedback',
      question: 'What did you learn from customer conversations?',
      type: 'textarea',
      required: false,
      placeholder: 'Summarize key insights from customer feedback...',
      helpText: 'Include pain points, willingness to pay, and solution preferences.'
    }
  ],
  
  'competitive-analysis': [
    {
      id: 'competitor-identification',
      question: 'List your main competitors',
      type: 'textarea',
      required: true,
      placeholder: 'List direct and indirect competitors...',
      helpText: 'Include both direct competitors and alternative solutions customers use.'
    },
    {
      id: 'competitive-advantage',
      question: 'What is your sustainable competitive advantage?',
      type: 'textarea',
      required: true,
      placeholder: 'Describe what makes you different and defensible...',
      helpText: 'Focus on advantages that are difficult for competitors to copy.'
    }
  ]
}

export const BUSINESS_PILLARS_QUESTIONS = {
  'business-model': [
    {
      id: 'revenue-model',
      question: 'How will your business make money?',
      type: 'multiple-choice',
      required: true,
      options: [
        { value: 'product-sales', label: 'Product sales', description: 'Sell physical or digital products' },
        { value: 'service-fees', label: 'Service fees', description: 'Charge for services or consulting' },
        { value: 'subscription', label: 'Subscription model', description: 'Recurring monthly/annual fees' },
        { value: 'marketplace', label: 'Marketplace commission', description: 'Take percentage of transactions' },
        { value: 'advertising', label: 'Advertising revenue', description: 'Monetize through ads' },
        { value: 'freemium', label: 'Freemium model', description: 'Free basic, paid premium features' }
      ]
    },
    {
      id: 'pricing-strategy',
      question: 'What is your pricing strategy?',
      type: 'textarea',
      required: true,
      placeholder: 'Describe your pricing approach and rationale...',
      helpText: 'Include price points, pricing model, and how you determined these prices.'
    }
  ],
  
  'operations': [
    {
      id: 'key-activities',
      question: 'What are the key activities your business must perform?',
      type: 'textarea',
      required: true,
      placeholder: 'List the core activities needed to deliver value...',
      helpText: 'Include production, marketing, sales, customer service, etc.'
    },
    {
      id: 'key-resources',
      question: 'What key resources does your business need?',
      type: 'textarea',
      required: true,
      placeholder: 'List physical, intellectual, human, and financial resources...',
      helpText: 'Include equipment, technology, people, capital, and intellectual property.'
    }
  ]
}


// ─── Phase 5: Product Concept Testing ──────────────────────────────────────────
// CEO Section 5: "Do real people respond positively to this specific concept?"
// Question IDs match src/services/phase5_concept_service.py exactly (17 questions, 4 sections).
export const PRODUCT_CONCEPT_TESTING_QUESTIONS = {
  'test-design': {
    id: 'test-design',
    title: 'Test Design',
    questions: [
      {
        id: 'pct-s1-1',
        question: 'Describe the product/service concept exactly as you presented it to test participants',
        type: 'textarea',
        required: true,
        placeholder: 'The concept, offer, or prototype as shown or explained to real people...',
        helpText: 'Be precise — this is the exact pitch or demo people reacted to, not your internal vision.'
      },
      {
        id: 'pct-s1-2',
        question: 'Who did you test this concept with?',
        type: 'textarea',
        required: true,
        placeholder: 'Describe the specific people or group you tested with...',
        helpText: 'Real target customers give far more reliable signal than friends, family, or generic strangers.'
      },
      {
        id: 'pct-s1-3',
        question: 'What core value proposition did you communicate?',
        type: 'textarea',
        placeholder: 'The single benefit or promise you led with...',
      },
      {
        id: 'pct-s1-4',
        question: 'What would count as success for this test?',
        type: 'textarea',
        placeholder: 'e.g. 3 pre-orders, 5 people asking for early access, one signed pilot...',
        helpText: 'Define this before looking at results — it prevents rationalizing weak signals afterward.'
      }
    ]
  },
  'method': {
    id: 'method',
    title: 'Testing Method',
    questions: [
      {
        id: 'pct-s2-1',
        question: 'How did you test the concept?',
        type: 'textarea',
        placeholder: 'e.g. in-person demo, landing page, pre-order page, clickable prototype, pitch call...',
      },
      {
        id: 'pct-s2-2',
        question: 'How many people did you show or present this concept to?',
        type: 'text',
        required: true,
        placeholder: 'e.g. 12',
        helpText: 'Enter a number. This is your total contact count for this test round.'
      },
      {
        id: 'pct-s2-3',
        question: 'How did you select these test participants?',
        type: 'textarea',
        placeholder: 'e.g. existing network, cold outreach, social media, a specific community...',
        helpText: 'A biased or overly friendly sample inflates apparent interest.'
      },
      {
        id: 'pct-s2-4',
        question: 'Describe exactly what you showed or said to them',
        type: 'textarea',
        placeholder: 'The script, demo flow, or materials used during the test...',
      }
    ]
  },
  'response': {
    id: 'response',
    title: 'Response & Signals',
    questions: [
      {
        id: 'pct-s3-1',
        question: 'Did people understand the concept quickly, without you re-explaining?',
        type: 'textarea',
        placeholder: 'What did you notice about how fast/easily they got it...',
      },
      {
        id: 'pct-s3-2',
        question: 'Overall, how would you categorize their interest?',
        type: 'select',
        required: true,
        options: [
          { value: 'STRONG', label: 'Strong', description: 'Multiple people asked to buy, sign up, or commit' },
          { value: 'MODERATE', label: 'Moderate', description: 'Positive reaction but no concrete action taken' },
          { value: 'POLITE', label: 'Polite', description: 'Friendly responses but vague, non-committal' },
          { value: 'CONFUSED', label: 'Confused', description: 'They did not understand what you offered' },
          { value: 'NEGATIVE', label: 'Negative', description: 'Rejected or clearly uninterested' }
        ]
      },
      {
        id: 'pct-s3-3',
        question: 'What objections, hesitations, or concerns came up?',
        type: 'textarea',
        placeholder: 'Price, timing, complexity, trust, alternatives already used, risk...',
        helpText: 'Quote people directly where possible — specific objections are more useful than summaries.'
      },
      {
        id: 'pct-s3-4',
        question: 'What concrete signals of intent did you observe?',
        type: 'textarea',
        placeholder: 'e.g. asked to buy, asked for updates, referred someone else, asked about pricing...',
      },
      {
        id: 'pct-s3-5',
        question: 'How many people took a concrete action (sign-up, pre-order, pilot agreement, payment, booking)?',
        type: 'text',
        placeholder: 'e.g. 2',
        helpText: 'Enter a number. Count only real commitments, not verbal encouragement.'
      }
    ]
  },
  'evidence': {
    id: 'evidence',
    title: 'Evidence & Next Step',
    questions: [
      {
        id: 'pct-s4-1',
        question: 'What worked well? What resonated most?',
        type: 'textarea',
        placeholder: 'The parts of the concept that got the strongest positive reaction...',
      },
      {
        id: 'pct-s4-2',
        question: 'What are the biggest blockers preventing adoption right now?',
        type: 'textarea',
        placeholder: 'The concrete reasons people would not act today...',
      },
      {
        id: 'pct-s4-3',
        question: 'How strong is the evidence overall?',
        type: 'select',
        required: true,
        options: [
          { value: 'STRONG', label: 'Strong', description: 'Multiple concrete commitments (payment, signed pilot, pre-order)' },
          { value: 'MODERATE', label: 'Moderate', description: 'Positive signals but no firm commitments yet' },
          { value: 'WEAK', label: 'Weak', description: 'Mostly polite feedback, little real signal' },
          { value: 'VERY_WEAK', label: 'Very weak', description: 'Confused or negative reactions dominated' }
        ]
      },
      {
        id: 'pct-s4-4',
        question: 'What would you change about the concept based on this feedback?',
        type: 'textarea',
        placeholder: 'Specific changes to messaging, pricing, scope, or audience...',
      }
    ]
  }
};

// ─── Phase 6: Business Development ─────────────────────────────────────────────
// CEO Section 6: "Can we build the necessary business components so the venture can actually function?"
// Question IDs match src/services/phase6_business_dev_service.py exactly (21 questions, 5 sections).
export const BUSINESS_DEVELOPMENT_QUESTIONS = {
  'venture-summary': {
    id: 'venture-summary',
    title: 'Venture Summary',
    questions: [
      {
        id: 'bd-s1-1',
        question: 'Describe your venture in its current, validated form',
        type: 'textarea',
        required: true,
        placeholder: 'What you are building, for whom, and why — based on what testing has confirmed so far...',
      },
      {
        id: 'bd-s1-2',
        question: 'What is your core value proposition?',
        type: 'textarea',
        required: true,
        placeholder: 'The single clearest reason customers choose you...',
      },
      {
        id: 'bd-s1-3',
        question: 'Who is your target customer, specifically?',
        type: 'textarea',
        placeholder: 'The validated segment, not a broad demographic...',
      },
      {
        id: 'bd-s1-4',
        question: 'What is your unique, defensible advantage?',
        type: 'textarea',
        placeholder: 'What is hard for a competitor to copy quickly...',
      }
    ]
  },
  'financial-model': {
    id: 'financial-model',
    title: 'Financial Model',
    questions: [
      {
        id: 'bd-s2-1',
        question: 'What is your revenue model?',
        type: 'textarea',
        required: true,
        placeholder: 'How money actually comes in — subscription, transaction fee, one-time sale, service fee...',
      },
      {
        id: 'bd-s2-2',
        question: 'What is your pricing approach?',
        type: 'textarea',
        placeholder: 'Price points and the reasoning behind them...',
      },
      {
        id: 'bd-s2-3',
        question: 'What are your key cost assumptions?',
        type: 'textarea',
        placeholder: 'Main costs to deliver the product/service and run the venture...',
      },
      {
        id: 'bd-s2-4',
        question: 'What is your runway and funding plan?',
        type: 'textarea',
        placeholder: 'How long you can operate, and how you plan to fund the next stage...',
      }
    ]
  },
  'go-to-market': {
    id: 'go-to-market',
    title: 'Go-to-Market',
    questions: [
      {
        id: 'bd-s3-1',
        question: 'How will you get your first customers?',
        type: 'textarea',
        required: true,
        placeholder: 'The concrete plan for landing the first real customers or users...',
      },
      {
        id: 'bd-s3-2',
        question: 'What acquisition channels will you use?',
        type: 'textarea',
        placeholder: 'Where your target customers actually are, and how you reach them...',
      },
      {
        id: 'bd-s3-3',
        question: 'What are your launch milestones?',
        type: 'textarea',
        placeholder: 'Concrete, dated milestones for the launch period...',
      },
      {
        id: 'bd-s3-4',
        question: 'What partnerships matter for this go-to-market plan?',
        type: 'textarea',
        placeholder: 'Distribution partners, suppliers, referral sources...',
      }
    ]
  },
  'operations': {
    id: 'operations',
    title: 'Operations & Legal',
    questions: [
      {
        id: 'bd-s4-1',
        question: 'What is your legal/tax structure decision?',
        type: 'textarea',
        required: true,
        placeholder: 'Entity type, jurisdiction, registration status — or explicitly state it is still unresolved...',
        helpText: 'If this is unresolved or unclear, say so directly — vague answers here block progress on purpose.'
      },
      {
        id: 'bd-s4-2',
        question: 'What are your key operating processes?',
        type: 'textarea',
        placeholder: 'How the venture actually runs day to day...',
      },
      {
        id: 'bd-s4-3',
        question: 'What tools and systems will you use?',
        type: 'textarea',
        placeholder: 'Software, platforms, and systems needed to operate...',
      },
      {
        id: 'bd-s4-4',
        question: 'What professional support do you still need?',
        type: 'textarea',
        placeholder: 'Legal, accounting, or other professional gaps you have not yet resolved...',
      }
    ]
  },
  'risk-roadmap': {
    id: 'risk-roadmap',
    title: 'Risk & Roadmap',
    questions: [
      {
        id: 'bd-s5-1',
        question: 'What are your top risks right now?',
        type: 'textarea',
        placeholder: 'The risks most likely to derail this venture...',
      },
      {
        id: 'bd-s5-2',
        question: 'What is your mitigation plan for those risks?',
        type: 'textarea',
        placeholder: 'Concrete steps to reduce or monitor each top risk...',
      },
      {
        id: 'bd-s5-3',
        question: 'What will you do in the next 30 days?',
        type: 'textarea',
        required: false,
        placeholder: 'Specific, dated actions for the next 30 days...',
      },
      {
        id: 'bd-s5-4',
        question: 'What will you do in the next 60 days?',
        type: 'textarea',
        placeholder: 'Specific, dated actions for days 31-60...',
      },
      {
        id: 'bd-s5-5',
        question: 'What will you do in the next 90 days?',
        type: 'textarea',
        placeholder: 'Specific, dated actions for days 61-90...',
      }
    ]
  }
};

// ─── Phase 7: Business Prototype Testing ───────────────────────────────────────
// CEO Section 7: "Does the venture work when real people, money, operations, and constraints are involved?"
// Question IDs match src/services/phase7_prototype_service.py exactly (12 questions, 6 sections).
export const BUSINESS_PROTOTYPE_TESTING_QUESTIONS = {
  'traction': {
    id: 'traction',
    title: 'Traction Evidence',
    questions: [
      {
        id: 'pt-s1-1',
        question: 'What kind of traction have you generated so far?',
        type: 'select',
        required: true,
        options: [
          { value: 'paying_customers', label: 'Paying customers', description: 'Real money has changed hands' },
          { value: 'pilot_contracts', label: 'Pilot contracts', description: 'Signed pilot agreements' },
          { value: 'signed_agreements', label: 'Signed agreements', description: 'Formal commitments, not yet paid' },
          { value: 'active_users', label: 'Active users', description: 'People using it, not necessarily paying' },
          { value: 'signups', label: 'Signups', description: 'Registered interest, not yet active' },
          { value: 'partnerships', label: 'Partnerships', description: 'Formal partner commitments' },
          { value: 'interest_expressed', label: 'Interest expressed', description: 'Verbal or written interest only' },
          { value: 'meetings_held', label: 'Meetings held', description: 'Conversations, no commitments yet' },
          { value: 'none', label: 'None yet', description: 'No traction to report' }
        ]
      },
      {
        id: 'pt-s1-2',
        question: 'How many of that traction type do you have?',
        type: 'text',
        placeholder: 'e.g. 5',
        helpText: 'Enter a number — customers, contracts, users, etc. matching what you selected above.'
      }
    ]
  },
  'conversion': {
    id: 'conversion',
    title: 'Conversion & Sales',
    questions: [
      {
        id: 'pt-s2-1',
        question: 'How many people or organizations did you reach out to?',
        type: 'text',
        required: true,
        placeholder: 'e.g. 40',
        helpText: 'Total outreach count for this testing period.'
      },
      {
        id: 'pt-s2-2',
        question: 'How many of those converted into a customer, user, or committed partner?',
        type: 'text',
        placeholder: 'e.g. 6',
      }
    ]
  },
  'delivery': {
    id: 'delivery',
    title: 'Delivery & Operations',
    questions: [
      {
        id: 'pt-s3-1',
        question: 'How successfully did you deliver the product/service to real customers?',
        type: 'select',
        required: true,
        options: [
          { value: 'fully_delivered', label: 'Fully delivered', description: 'Delivered as promised, on time' },
          { value: 'mostly_delivered', label: 'Mostly delivered', description: 'Minor gaps but largely worked' },
          { value: 'partially_delivered', label: 'Partially delivered', description: 'Significant gaps or delays' },
          { value: 'not_delivered', label: 'Not delivered', description: 'Could not deliver as promised' }
        ]
      },
      {
        id: 'pt-s3-2',
        question: 'What operational issues came up during delivery?',
        type: 'textarea',
        placeholder: 'Bottlenecks, delays, quality issues, capacity limits...',
      }
    ]
  },
  'financial-reality': {
    id: 'financial-reality',
    title: 'Financial Reality',
    questions: [
      {
        id: 'pt-s4-1',
        question: 'How did actual revenue compare to plan?',
        type: 'select',
        required: true,
        options: [
          { value: 'above_plan', label: 'Above plan', description: 'Exceeded projections' },
          { value: 'on_plan', label: 'On plan', description: 'Matched projections' },
          { value: 'below_plan', label: 'Below plan', description: 'Fell short of projections' },
          { value: 'no_revenue_yet', label: 'No revenue yet', description: 'Nothing collected so far' }
        ]
      },
      {
        id: 'pt-s4-2',
        question: 'How did actual costs compare to plan?',
        type: 'select',
        options: [
          { value: 'under_budget', label: 'Under budget' },
          { value: 'on_budget', label: 'On budget' },
          { value: 'over_budget', label: 'Over budget' }
        ]
      }
    ]
  },
  'customer-response': {
    id: 'customer-response',
    title: 'Customer Response',
    questions: [
      {
        id: 'pt-s5-1',
        question: 'How satisfied were the real customers/users who tried it?',
        type: 'select',
        required: true,
        options: [
          { value: 'very_satisfied', label: 'Very satisfied' },
          { value: 'satisfied', label: 'Satisfied' },
          { value: 'neutral', label: 'Neutral' },
          { value: 'dissatisfied', label: 'Dissatisfied' }
        ]
      },
      {
        id: 'pt-s5-2',
        question: 'Did you see repeat interest?',
        type: 'select',
        options: [
          { value: 'yes_repeat_customers', label: 'Yes — repeat customers' },
          { value: 'yes_referrals', label: 'Yes — referrals to others' },
          { value: 'no', label: 'No repeat interest yet' },
          { value: 'unknown', label: "Too early to know" }
        ]
      }
    ]
  },
  'founder-performance': {
    id: 'founder-performance',
    title: 'Founder Performance',
    questions: [
      {
        id: 'pt-s6-1',
        question: 'How much of your planned prototype testing did you actually follow through on?',
        type: 'select',
        options: [
          { value: 'completed_all', label: 'Completed all of it' },
          { value: 'completed_most', label: 'Completed most of it' },
          { value: 'completed_some', label: 'Completed some of it' },
          { value: 'completed_little', label: 'Completed very little' }
        ]
      },
      {
        id: 'pt-s6-2',
        question: 'How did you adapt when things did not go as planned?',
        type: 'select',
        options: [
          { value: 'adapted_quickly', label: 'Adapted quickly on my own' },
          { value: 'adapted_with_support', label: 'Adapted with help from others' },
          { value: 'struggled_to_adapt', label: 'Struggled to adapt' }
        ]
      }
    ]
  }
};

