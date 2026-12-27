import { createBrowserRouter } from 'react-router'

import { AnswersPage } from './answers/AnswersPage'
import { AccountsPage } from './account/AccountsPage'
import { PasskeysPage } from './account/PasskeysPage'
import { AccessPage, LoginPage } from './Entrance'
import { InvitationPage } from './InvitationPage'
import { ReportPage } from './reports/ReportPage'
import { ReportsPage } from './reports/ReportsPage'
import { ProjectFrame, StudioFrame } from './Frame'
import { CodesPage } from './stations/CodesPage'
import { PlacesPage } from './places/PlacesPage'
import { ProjectTextsPage, StandardTextsPage } from './texts/TextsPages'
import { ChangesPage } from './projects/ChangesPage'
import { PeoplePage } from './projects/PeoplePage'
import { ProjectsPage } from './projects/ProjectsPage'
import { SettingsPage } from './projects/SettingsPage'
import { SurveysPage } from './projects/SurveysPage'
import { OverviewPage } from './overview/OverviewPage'
import { SurveyPage } from './editor/SurveyPage'
import { Problem } from './ui/Problem'

export function createRouter() {
  return createBrowserRouter([
    { path: '/studio/login', element: <LoginPage /> },
    { path: '/studio/invitation', element: <InvitationPage /> },
    { path: '/studio/access', element: <AccessPage /> },
    { path: '/studio/report', element: <ReportPage /> },
    {
      path: '/studio',
      element: <StudioFrame />,
      errorElement: <Problem />,
      children: [
        { index: true, element: <ProjectsPage /> },
        { path: 'account', element: <PasskeysPage />, errorElement: <Problem /> },
        { path: 'accounts', element: <AccountsPage />, errorElement: <Problem /> },
        { path: 'reports', element: <ReportsPage />, errorElement: <Problem /> },
        { path: 'texts', element: <StandardTextsPage />, errorElement: <Problem /> },
        {
          path: 'projects/:project',
          element: <ProjectFrame />,
          errorElement: <Problem />,
          children: [
            { index: true, element: <SurveysPage /> },
            { path: 'places', element: <PlacesPage /> },
            { path: 'texts', element: <ProjectTextsPage /> },
            { path: 'people', element: <PeoplePage /> },
            { path: 'changes', element: <ChangesPage /> },
            { path: 'settings', element: <SettingsPage /> },
            { path: 'surveys/:survey', element: <OverviewPage /> },
            { path: 'surveys/:survey/edit', element: <SurveyPage /> },
            { path: 'surveys/:survey/qr-codes', element: <CodesPage /> },
            { path: 'surveys/:survey/answers', element: <AnswersPage /> },
          ],
        },
      ],
    },
    { path: '*', element: <Problem /> },
  ])
}
