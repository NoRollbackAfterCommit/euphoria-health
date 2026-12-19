import { ClipboardCheck, ListChecks, MessageSquareReply, PlusCircle, ReceiptIndianRupee, Rows3, TrendingDown } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const ApproveFile = lazyPage(() => import('./pages/Approve'), 'ApproveFile')
const ApproveList = lazyPage(() => import('./pages/Approve'), 'ApproveList')
const Bill = lazyPage(() => import('./pages/Bill'), 'Bill')
const CheckResult = lazyPage(() => import('./pages/CheckResult'), 'CheckResult')
const ClaimFile = lazyPage(() => import('./pages/ClaimFile'), 'ClaimFile')
const Compare = lazyPage(() => import('./pages/Compare'), 'Compare')
const Outcomes = lazyPage(() => import('./pages/Outcomes'), 'Outcomes')
const Queries = lazyPage(() => import('./pages/Queries'), 'Queries')
const Queue = lazyPage(() => import('./pages/Queue'), 'Queue')
const RuleDetail = lazyPage(() => import('./pages/Rules'), 'RuleDetail')
const RulesList = lazyPage(() => import('./pages/Rules'), 'RulesList')
const StartClaim = lazyPage(() => import('./pages/StartClaim'), 'StartClaim')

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
