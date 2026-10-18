import React, { useState, useEffect, useCallback } from 'react'
import { useAuth } from '../../contexts/AuthContext'
import { useAssessment } from '../../contexts/AssessmentContext'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card'
import { Progress } from '../ui/progress'
import { Badge } from '../ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../ui/tabs'
import { Button } from '../ui/button'
import {
  User, 
  TrendingUp, 
  Calendar, 
  Target, 
  Award, 
  BarChart3, 
  Clock, 
  CheckCircle,
  AlertCircle,
  Star,
  Download,
  Share2,
  RefreshCw
} from 'lucide-react'

const PHASES = [
  { id: 'self_discovery', name: 'Self Discovery', duration: '60-90 min', category: 'Foundation' },
  { id: 'idea_discovery', name: 'Idea Discovery', duration: '90-120 min', category: 'Foundation' },
  { id: 'market_research', name: 'Market Research', duration: '2-3 weeks', category: 'Foundation' },
  { id: 'business_pillars', name: 'Business Pillars', duration: '1-2 weeks', category: 'Foundation' },
  { id: 'product_concept_testing', name: 'Product Concept Testing', duration: '3-4 days', category: 'Implementation' },
  { id: 'business_development', name: 'Business Development', duration: '1-2 weeks', category: 'Implementation' },
  { id: 'business_prototype_testing', name: 'Business Prototype Testing', duration: '2-4 weeks', category: 'Implementation' },
]

const UserDashboard = () => {
  const { user, isAuthenticated } = useAuth()
  const { assessmentData, calculateOverallProgress, getCompletedPhases } = useAssessment()
  const [dashboardData, setDashboardData] = useState(null)
  const [loading, setLoading] = useState(true)

  const getCurrentPhase = useCallback(() => {
    for (const phase of PHASES) {
      const phaseData = assessmentData[phase.id]
      if (!phaseData?.completed) {
        return phase
      }
    }
    return PHASES[PHASES.length - 1]
  }, [assessmentData])

  const calculateTimeSpent = useCallback(() => {
    const completedCount = Object.values(assessmentData).filter(data => data?.completed).length
    return completedCount * 45
  }, [assessmentData])

  const calculateAchievements = useCallback(() => {
    const achievements = []
    const completedCount = Object.values(assessmentData).filter(data => data?.completed).length
    
    if (completedCount >= 1) achievements.push({ name: 'First Steps', description: 'Completed your first assessment phase', icon: '🎯' })
    if (completedCount >= 4) achievements.push({ name: 'Foundation Builder', description: 'Completed all foundation phases', icon: '🏗️' })
    if (completedCount >= 7) achievements.push({ name: 'Journey Complete', description: 'Completed the entire assessment', icon: '🏆' })
    
    // Check for specific achievements
    if (assessmentData['self_discovery']?.archetype) {
      achievements.push({ name: 'Self-Aware', description: 'Discovered your entrepreneur archetype', icon: '🧠' })
    }
    
    return achievements
  }, [assessmentData])

  const generateInsights = useCallback(() => {
    const insights = []
    const overallProgress = calculateOverallProgress()
    
    if (overallProgress > 75) {
      insights.push({
        type: 'success',
        title: 'Excellent Progress!',
        description: 'You\'re well on your way to completing your entrepreneurial assessment.'
      })
    } else if (overallProgress > 25) {
      insights.push({
        type: 'info',
        title: 'Keep Going!',
        description: 'You\'ve made good progress. Continue with the next phase to build momentum.'
      })
    } else {
      insights.push({
        type: 'warning',
        title: 'Get Started',
        description: 'Begin your entrepreneurial journey by completing the Self Discovery assessment.'
      })
    }

    return insights
  }, [calculateOverallProgress])

  const loadDashboardData = useCallback(async () => {
    try {
      setLoading(true)
      const overallProgress = calculateOverallProgress()
      const completedPhases = getCompletedPhases()
      const currentPhase = getCurrentPhase()
      const timeSpent = calculateTimeSpent()
      const achievements = calculateAchievements()
      const insights = generateInsights()

      setDashboardData({
        overallProgress,
        completedPhases: completedPhases.length,
        totalPhases: PHASES.length,
        currentPhase,
        timeSpent,
        achievements,
        insights,
        phaseProgress: PHASES.map(phase => ({
          ...phase,
          progress: assessmentData[phase.id]?.progress || 0,
          completed: assessmentData[phase.id]?.completed || false,
          lastUpdated: assessmentData[phase.id]?.lastUpdated
        }))
      })
    } catch (error) {
      console.error('Error loading dashboard data:', error)
    } finally {
      setLoading(false)
    }
  }, [assessmentData, calculateAchievements, calculateOverallProgress, calculateTimeSpent, generateInsights, getCompletedPhases, getCurrentPhase])

  useEffect(() => {
    if (isAuthenticated) loadDashboardData()
  }, [isAuthenticated, loadDashboardData])

  const exportData = () => {
    const exportData = {
      user: user,
      assessmentData: assessmentData,
      dashboardData: dashboardData,
      exportDate: new Date().toISOString()
    }
    
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `changepreneurship-assessment-${user?.username || 'user'}-${new Date().toISOString().split('T')[0]}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-card flex items-center justify-center">
        <Card className="w-full max-w-md bg-card border-border">
          <CardHeader className="text-center">
            <CardTitle className="text-foreground">Sign In Required</CardTitle>
            <CardDescription className="text-muted-foreground">
              Please sign in to view your dashboard and assessment progress.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-center">
            <Button className="bg-primary hover:bg-primary">
              Sign In to Continue
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-card flex items-center justify-center">
        <div className="flex items-center space-x-2 text-foreground">
          <RefreshCw className="h-6 w-6 animate-spin" />
          <span>Loading your dashboard...</span>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-card text-foreground">
      {/* Header */}
      <div className="bg-card border-b border-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="bg-primary p-3 rounded-lg">
                <User className="h-6 w-6 text-foreground" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-foreground">Welcome back, {user?.username}!</h1>
                <p className="text-muted-foreground">Track your entrepreneurial journey progress</p>
              </div>
            </div>
            <div className="flex items-center space-x-3">
              <Button variant="outline" onClick={exportData} className="border-border text-foreground hover:bg-card">
                <Download className="h-4 w-4 mr-2" />
                Export Data
              </Button>
              <Button variant="outline" className="border-border text-foreground hover:bg-card">
                <Share2 className="h-4 w-4 mr-2" />
                Share Progress
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Tabs defaultValue="overview" className="space-y-6">
          <TabsList className="bg-card border-border">
            <TabsTrigger value="overview" className="data-[state=active]:bg-primary">Overview</TabsTrigger>
            <TabsTrigger value="progress" className="data-[state=active]:bg-primary">Progress</TabsTrigger>
            <TabsTrigger value="insights" className="data-[state=active]:bg-primary">Insights</TabsTrigger>
            <TabsTrigger value="achievements" className="data-[state=active]:bg-primary">Achievements</TabsTrigger>
          </TabsList>

          {/* Overview Tab */}
          <TabsContent value="overview" className="space-y-6">
            {/* Key Metrics */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <Card className="bg-card border-border">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">Overall Progress</CardTitle>
                  <TrendingUp className="h-4 w-4 text-primary" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-foreground">{dashboardData?.overallProgress || 0}%</div>
                  <Progress value={dashboardData?.overallProgress || 0} className="mt-2" />
                </CardContent>
              </Card>

              <Card className="bg-card border-border">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">Completed Phases</CardTitle>
                  <CheckCircle className="h-4 w-4 text-green-700" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-foreground">
                    {dashboardData?.completedPhases || 0}/{dashboardData?.totalPhases || 7}
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">phases completed</p>
                </CardContent>
              </Card>

              <Card className="bg-card border-border">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">Estimated Time</CardTitle>
                  <Clock className="h-4 w-4 text-primary" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-foreground">{dashboardData?.timeSpent || 0}m</div>
                  <p className="text-xs text-muted-foreground mt-1">minutes estimated from completed phases</p>
                </CardContent>
              </Card>

              <Card className="bg-card border-border">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">Current Phase</CardTitle>
                  <Target className="h-4 w-4 text-primary" />
                </CardHeader>
                <CardContent>
                  <div className="text-lg font-bold text-foreground">{dashboardData?.currentPhase?.name || 'Not Started'}</div>
                  <p className="text-xs text-muted-foreground mt-1">{dashboardData?.currentPhase?.category || ''}</p>
                </CardContent>
              </Card>
            </div>

            {/* Current Phase Focus */}
            {dashboardData?.currentPhase && (
              <Card className="bg-card border-border">
                <CardHeader>
                  <CardTitle className="text-foreground flex items-center">
                    <Target className="h-5 w-5 mr-2 text-primary" />
                    Continue Your Journey
                  </CardTitle>
                  <CardDescription className="text-muted-foreground">
                    Your next step in the entrepreneurial assessment
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-lg font-semibold text-foreground">{dashboardData.currentPhase.name}</h3>
                      <p className="text-muted-foreground">Estimated time: {dashboardData.currentPhase.duration}</p>
                      <Badge variant="outline" className="mt-2 border-primary text-primary">
                        {dashboardData.currentPhase.category}
                      </Badge>
                    </div>
                    <Button className="bg-primary hover:bg-primary">
                      Continue Assessment
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Recent Insights */}
            {dashboardData?.insights && dashboardData.insights.length > 0 && (
              <Card className="bg-card border-border">
                <CardHeader>
                  <CardTitle className="text-foreground flex items-center">
                    <BarChart3 className="h-5 w-5 mr-2 text-primary" />
                    Insights & Recommendations
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  {dashboardData.insights.map((insight, index) => (
                    <div key={index} className="flex items-start space-x-3">
                      <div className={`p-2 rounded-lg ${
                        insight.type === 'success' ? 'bg-green-50 text-green-700' :
                        insight.type === 'warning' ? 'bg-yellow-50 text-amber-800' :
                        'bg-accent text-primary'
                      }`}>
                        {insight.type === 'success' ? <CheckCircle className="h-4 w-4" /> :
                         insight.type === 'warning' ? <AlertCircle className="h-4 w-4" /> :
                         <BarChart3 className="h-4 w-4" />}
                      </div>
                      <div>
                        <h4 className="font-semibold text-foreground">{insight.title}</h4>
                        <p className="text-muted-foreground text-sm">{insight.description}</p>
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Progress Tab */}
          <TabsContent value="progress" className="space-y-6">
            <Card className="bg-card border-border">
              <CardHeader>
                <CardTitle className="text-foreground">Assessment Progress</CardTitle>
                <CardDescription className="text-muted-foreground">
                  Track your progress through all 7 phases of the entrepreneurial journey
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-6">
                  {dashboardData?.phaseProgress?.map((phase, index) => (
                    <div key={phase.id} className="space-y-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-3">
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${
                            phase.completed ? 'bg-success text-foreground' :
                            phase.progress > 0 ? 'bg-primary text-foreground' :
                            'bg-muted text-muted-foreground'
                          }`}>
                            {phase.completed ? '✓' : index + 1}
                          </div>
                          <div>
                            <h3 className="font-semibold text-foreground">{phase.name}</h3>
                            <p className="text-sm text-muted-foreground">{phase.duration} • {phase.category}</p>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-sm font-semibold text-foreground">{phase.progress}%</div>
                          {phase.lastUpdated && (
                            <div className="text-xs text-muted-foreground">
                              {new Date(phase.lastUpdated).toLocaleDateString()}
                            </div>
                          )}
                        </div>
                      </div>
                      <Progress value={phase.progress} className="h-2" />
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Insights Tab */}
          <TabsContent value="insights" className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-card border-border">
                <CardHeader>
                  <CardTitle className="text-foreground">Entrepreneur Profile</CardTitle>
                </CardHeader>
                <CardContent>
                  {assessmentData['self_discovery']?.archetype ? (
                    <div className="space-y-4">
                      <div className="text-center">
                        <div className="text-2xl font-bold text-primary">
                          {assessmentData['self_discovery'].archetype.replace('-', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                        </div>
                        <p className="text-muted-foreground mt-2">Your Entrepreneur Archetype</p>
                      </div>
                      {/* Add more archetype details here */}
                    </div>
                  ) : (
                    <div className="text-center text-muted-foreground">
                      <p>Complete the Self Discovery assessment to see your entrepreneur profile</p>
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card className="bg-card border-border">
                <CardHeader>
                  <CardTitle className="text-foreground">Journey Timeline</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {Object.entries(assessmentData).map(([phaseId, data]) => {
                      if (data?.lastUpdated) {
                        const phase = PHASES.find(p => p.id === phaseId)
                        return (
                          <div key={phaseId} className="flex items-center space-x-3">
                            <Calendar className="h-4 w-4 text-primary" />
                            <div>
                              <div className="text-sm font-semibold text-foreground">{phase?.name}</div>
                              <div className="text-xs text-muted-foreground">
                                {new Date(data.lastUpdated).toLocaleDateString()}
                              </div>
                            </div>
                          </div>
                        )
                      }
                      return null
                    })}
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Achievements Tab */}
          <TabsContent value="achievements" className="space-y-6">
            <Card className="bg-card border-border">
              <CardHeader>
                <CardTitle className="text-foreground flex items-center">
                  <Award className="h-5 w-5 mr-2 text-primary" />
                  Your Achievements
                </CardTitle>
                <CardDescription className="text-muted-foreground">
                  Milestones you've reached on your entrepreneurial journey
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {dashboardData?.achievements?.map((achievement, index) => (
                    <div key={index} className="bg-card p-4 rounded-lg border border-border">
                      <div className="text-2xl mb-2">{achievement.icon}</div>
                      <h3 className="font-semibold text-foreground">{achievement.name}</h3>
                      <p className="text-sm text-muted-foreground mt-1">{achievement.description}</p>
                    </div>
                  ))}
                  
                  {(!dashboardData?.achievements || dashboardData.achievements.length === 0) && (
                    <div className="col-span-full text-center text-muted-foreground py-8">
                      <Star className="h-12 w-12 mx-auto mb-4 text-muted-foreground" />
                      <p>Complete assessment phases to unlock achievements!</p>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}

export default UserDashboard
