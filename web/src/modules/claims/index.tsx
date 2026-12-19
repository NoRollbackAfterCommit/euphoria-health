import { ClipboardCheck, ListChecks, MessageSquareReply, PlusCircle, ReceiptIndianRupee, Rows3, TrendingDown } from 'lucide-react'
import type { ModuleDef } from '../types'
import { ApproveFile, ApproveList } from './pages/Approve'
import { Bill } from './pages/Bill'
import { CheckResult } from './pages/CheckResult'
import { ClaimFile } from './pages/ClaimFile'
import { Compare } from './pages/Compare'
import { Outcomes } from './pages/Outcomes'
import { Queries } from './pages/Queries'
import { Queue } from './pages/Queue'
import { RuleDetail, RulesList } from './pages/Rules'
import { StartClaim } from './pages/StartClaim'

export const module: ModuleDef = {
  key: 'claims',
  name: 'Claims',
  tagline: 'Insurance claim files, ready first time',
  icon: ReceiptIndianRupee,
  base: '/claims',
  tabs: [
    { label: 'Queue', to: '/claims', icon: Rows3, end: true },
    { label: 'Start', to: '/claims/new', icon: PlusCircle },
    { label: 'Approve', to: '/claims/approve', icon: ClipboardCheck },
    { label: 'Queries', to: '/claims/queries', icon: MessageSquareReply },
    { label: 'Outcomes', to: '/claims/outcomes', icon: TrendingDown },
    { label: 'Rules', to: '/claims/rules', icon: ListChecks },
  ],
  routes: [
    { index: true, element: <Queue /> },
    { path: 'new', element: <StartClaim /> },
    { path: 'approve', element: <ApproveList /> },
    { path: 'approve/:id', element: <ApproveFile /> },
    { path: 'queries', element: <Queries /> },
    { path: 'queries/:qid', element: <Queries /> },
    { path: 'outcomes', element: <Outcomes /> },
    { path: 'rules', element: <RulesList /> },
    { path: 'rules/:pid', element: <RuleDetail /> },
    { path: 'findings/:fid/compare', element: <Compare /> },
    { path: ':id', element: <ClaimFile /> },
    { path: ':id/check', element: <CheckResult /> },
    { path: ':id/bill', element: <Bill /> },
  ],
}
