import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { PlanResponse } from '../api/types'
import { PLAN, allNoTravelPlan } from '../test/plan'
import RouteCards from './RouteCards'

function renderCards(plan: PlanResponse = PLAN) {
  const onHover = vi.fn()
  const onSelect = vi.fn()
  const { container } = render(<RouteCards plan={plan} selectedRouteId={null} onHover={onHover} onSelect={onSelect} />)
  const cards = Array.from(container.querySelectorAll<HTMLElement>('[data-route-id]'))
  const card = (id: string) => cards.find((c) => c.dataset.routeId === id)!
  return { cards, card, onHover, onSelect }
}

describe('RouteCards', () => {
  it('lists the cards in the order the API ranked them, with their rank', () => {
    const { cards } = renderCards()
    expect(cards.map((c) => c.dataset.routeId)).toEqual(['route-1', 'route-3', 'route-2'])
    cards.forEach((c, index) => expect(within(c).getByText(`rank ${index + 1}`)).toBeInTheDocument())
  })

  it("shows the API's reason with the recommended route's key numbers", () => {
    renderCards()
    const recommendation = within(screen.getByRole('region', { name: 'Recommendation' }))
    expect(recommendation.getByText('Recommended route')).toBeInTheDocument()
    expect(recommendation.getByText('Route 1')).toBeInTheDocument()
    expect(recommendation.getByText(PLAN.ranking.reason)).toBeInTheDocument()
    expect(recommendation.getByText('525.6 mi')).toBeInTheDocument()
    expect(recommendation.getByText('8 h 00 min')).toBeInTheDocument()
    expect(recommendation.getByText('Sat, 2:00 pm MST')).toBeInTheDocument()
    expect(recommendation.getByText('Low')).toBeInTheDocument() // worst weather on Route 1
    expect(screen.getByText(/Times are MST \(origin\)/)).toBeInTheDocument()
  })

  it('shows distance, duration, arrival, miles per level and average risk on each card', () => {
    const { card } = renderCards()
    const route2 = within(card('route-2'))
    expect(route2.getByText('Route 2')).toBeInTheDocument()
    expect(route2.getByText('617.1 mi · 9 h 32 min · arrives Sat, 3:32 pm MST')).toBeInTheDocument()
    expect(route2.getByRole('img')).toHaveAccessibleName('Low 317.1 mi, Moderate 200 mi, Severe 100 mi')
    expect(route2.getByText('Low 317.1 mi')).toBeInTheDocument()
    expect(route2.getByText('Moderate 200 mi')).toBeInTheDocument()
    expect(route2.getByText('Severe 100 mi')).toBeInTheDocument()
    expect(route2.queryByText(/^High /)).not.toBeInTheDocument() // levels with 0 miles are left out
    expect(route2.getByText('Average risk 0.81 (0 Low to 4 No Travel)')).toBeInTheDocument()

    const route1 = within(card('route-1'))
    expect(route1.getByText('525.6 mi · 8 h 00 min · arrives Sat, 2:00 pm MST')).toBeInTheDocument()
    expect(route1.getByText('Average risk 0.00 (0 Low to 4 No Travel)')).toBeInTheDocument()
  })

  it('puts the Recommended badge on the recommended route only', () => {
    const { card } = renderCards()
    expect(within(card('route-1')).getByText('Recommended')).toBeInTheDocument()
    expect(within(card('route-2')).queryByText('Recommended')).not.toBeInTheDocument()
    expect(within(card('route-3')).queryByText('Recommended')).not.toBeInTheDocument()
  })

  it('puts the No Travel badge on a No Travel route only', () => {
    const plan: PlanResponse = {
      ...PLAN,
      routes: PLAN.routes.map((r) =>
        r.id === 'route-2'
          ? { ...r, summary: { ...r.summary, miles_by_level: { ...r.summary.miles_by_level, NO_TRAVEL: 25 }, no_travel: true } }
          : r,
      ),
    }
    const { card } = renderCards(plan)
    expect(within(card('route-2')).getByText('No Travel')).toBeInTheDocument()
    expect(within(card('route-2')).getByText('No Travel 25 mi')).toBeInTheDocument()
    expect(within(card('route-1')).queryByText('No Travel')).not.toBeInTheDocument()
    expect(within(card('route-3')).queryByText('No Travel')).not.toBeInTheDocument()
  })

  it('warns instead of recommending when every route has No Travel conditions', () => {
    const plan = allNoTravelPlan()
    renderCards(plan)
    const recommendation = within(screen.getByRole('region', { name: 'Recommendation' }))
    expect(recommendation.getByText('Least risky, but every route has No Travel conditions')).toBeInTheDocument()
    expect(recommendation.queryByText('Recommended route')).not.toBeInTheDocument()
    expect(recommendation.getByText(plan.ranking.reason)).toBeInTheDocument()
    expect(recommendation.getByText('No Travel')).toBeInTheDocument() // worst weather
  })

  it('reports hover and selection by route id', () => {
    const { card, onHover, onSelect } = renderCards()
    fireEvent.mouseEnter(card('route-3'))
    expect(onHover).toHaveBeenLastCalledWith('route-3')
    fireEvent.mouseLeave(card('route-3'))
    expect(onHover).toHaveBeenLastCalledWith(null)
    fireEvent.click(within(card('route-3')).getByRole('button'))
    expect(onSelect).toHaveBeenCalledWith('route-3')
  })
})
