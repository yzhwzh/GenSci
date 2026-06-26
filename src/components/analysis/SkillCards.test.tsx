import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import SkillCards from './SkillCards'

vi.mock('../../api/analysis', () => ({
  fetchSkills: vi.fn(() => Promise.resolve([
    { name: 'get_gene_expression', description: 'Show gene expression', has_tool: true, has_skill_md: true },
    { name: 'get_data_summary', description: 'Dataset summary', has_tool: true, has_skill_md: true },
  ])),
}))

describe('SkillCards', () => {
  it('renders skill cards', async () => {
    render(<SkillCards />)
    expect(await screen.findByText('get gene expression')).toBeInTheDocument()
    expect(screen.getByText('get data summary')).toBeInTheDocument()
  })

  it('shows tool badges', async () => {
    render(<SkillCards />)
    await screen.findByText('get gene expression') // wait for load
    const badges = screen.getAllByText('tool')
    expect(badges.length).toBeGreaterThanOrEqual(1)
  })
})
