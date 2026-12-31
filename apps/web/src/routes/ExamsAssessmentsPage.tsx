// School Admin console for Study Mode opt-in, Question Bank, Quizzes, Papers, and Exam Marks.

import { useEffect, useState } from 'react'
import { fetchSchoolClasses, fetchSections } from '../api/academicApi'
import {
  fetchStudyHintsSetting,
  updateStudyHintsSetting,
} from '../api/assessmentsApi'
import { ApiError } from '../api/client'
import { fetchSubjects } from '../api/syllabusApi'
import { useAuth } from '../auth/useAuth'
import { MarksReportCardsPanel } from '../components/academics/MarksReportCardsPanel'
import { MindMapsAndModelPapersPanel } from '../components/academics/MindMapsAndModelPapersPanel'
import { QuestionBankPanel } from '../components/academics/QuestionBankPanel'
import { QuizzesPapersPanel } from '../components/academics/QuizzesPapersPanel'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  Skeleton,
} from '../components/ui'
import type { SchoolClass, SchoolSection } from '../types/academic'
import type { SubjectItem } from '../types/syllabus'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import { formatSchoolStatusLabel } from '../utils/labels'

type ExamsTab = 'BANK' | 'QUIZZES_PAPERS' | 'MARKS' | 'STUDIO'

export default function ExamsAssessmentsPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const [activeTab, setActiveTab] = useState<ExamsTab>('BANK')
  const [classes, setClasses] = useState<SchoolClass[]>([])
  const [sections, setSections] = useState<SchoolSection[]>([])
  const [subjects, setSubjects] = useState<SubjectItem[]>([])
  const [studyHintsEnabled, setStudyHintsEnabled] = useState(false)
  const [togglingHints, setTogglingHints] = useState(false)
  const [loadedSchoolId, setLoadedSchoolId] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [banner, setBanner] = useState<string | null>(null)

  const targetSchoolId = isApproved ? (school?.id ?? 'approved') : null
  const loadingSetup = targetSchoolId !== null && loadedSchoolId !== targetSchoolId

  useEffect(() => {
    if (!targetSchoolId) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchSchoolClasses({ limit: 100, offset: 0, signal: controller.signal }),
      fetchSections({ limit: 100, offset: 0, signal: controller.signal }),
      fetchSubjects({ limit: 100, offset: 0, signal: controller.signal }),
      fetchStudyHintsSetting(controller.signal),
    ])
      .then(([clsRes, secRes, subjRes, hintsRes]) => {
        if (!active) {
          return
        }
        setClasses(clsRes.items)
        setSections(secRes.items)
        setSubjects(subjRes.items)
        setStudyHintsEnabled(hintsRes.ai_study_hints_enabled)
        setErrorMessage(null)
        setLoadedSchoolId(targetSchoolId)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setErrorMessage(formatAcademicErrorMessage(err))
        } else {
          setErrorMessage('Could not load exam and curriculum settings right now.')
        }
        setLoadedSchoolId(targetSchoolId)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [targetSchoolId])

  async function handleToggleStudyHints() {
    setTogglingHints(true)
    setErrorMessage(null)
    setBanner(null)
    try {
      const updated = await updateStudyHintsSetting(!studyHintsEnabled)
      setStudyHintsEnabled(updated.ai_study_hints_enabled)
      setBanner(
        updated.ai_study_hints_enabled
          ? 'Student Study Mode hints enabled for families with active data processing consent.'
          : 'Student Study Mode hints paused across the school.',
      )
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not update Study Mode setting.'))
    } finally {
      setTogglingHints(false)
    }
  }

  if (!isApproved) {
    return (
      <div className="vs-stack">
        <Alert
          variant="warning"
          title="Account awaiting approval"
          message={`Your school status is currently ${schoolStatusMeta.label}. Question bank and exam controls unlock after platform approval.`}
        />
      </div>
    )
  }

  return (
    <div className="vs-stack">
      {banner ? <Alert variant="success" title="Setting updated" message={banner} /> : null}
      {errorMessage ? <Alert variant="error" title="Notice" message={errorMessage} /> : null}

      <Card>
        <CardHeader
          title="Student Study Mode Hints"
          subtitle="Allow guided study hints in Student Study Mode only when parent data processing consent is active."
          actions={
            <div className="vs-row-actions">
              <Badge variant={studyHintsEnabled ? 'success' : 'neutral'}>
                {studyHintsEnabled ? 'Enabled' : 'Disabled'}
              </Badge>
              <Button
                variant="outlinePrimary"
                isLoading={togglingHints}
                loadingLabel="Saving..."
                onClick={() => void handleToggleStudyHints()}
              >
                {studyHintsEnabled ? 'Disable Study Hints' : 'Enable Study Hints'}
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-filter-pills" role="tablist" aria-label="Exam management views">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'BANK'}
              className={`vs-pill-btn${activeTab === 'BANK' ? ' vs-pill-btn--active' : ''}`}
              onClick={() => setActiveTab('BANK')}
            >
              Question Bank
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'QUIZZES_PAPERS'}
              className={`vs-pill-btn${activeTab === 'QUIZZES_PAPERS' ? ' vs-pill-btn--active' : ''}`}
              onClick={() => setActiveTab('QUIZZES_PAPERS')}
            >
              Quizzes & Papers
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'MARKS'}
              className={`vs-pill-btn${activeTab === 'MARKS' ? ' vs-pill-btn--active' : ''}`}
              onClick={() => setActiveTab('MARKS')}
            >
              Exam Marks & Report Cards
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'STUDIO'}
              className={`vs-pill-btn${activeTab === 'STUDIO' ? ' vs-pill-btn--active' : ''}`}
              onClick={() => setActiveTab('STUDIO')}
            >
              Mind Maps &amp; Model Papers
            </button>
          </div>
        </CardBody>
      </Card>

      {loadingSetup ? (
        <Card>
          <CardBody>
            <Skeleton lines={4} label="Loading exam setup" />
          </CardBody>
        </Card>
      ) : activeTab === 'BANK' ? (
        <QuestionBankPanel classes={classes} subjects={subjects} />
      ) : activeTab === 'QUIZZES_PAPERS' ? (
        <QuizzesPapersPanel sections={sections} subjects={subjects} />
      ) : activeTab === 'MARKS' ? (
        <MarksReportCardsPanel sections={sections} subjects={subjects} />
      ) : (
        <MindMapsAndModelPapersPanel sections={sections} subjects={subjects} />
      )}
    </div>
  )
}
