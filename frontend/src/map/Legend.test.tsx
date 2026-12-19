import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Legend from './Legend'

describe('Legend', () => {
  it('lists the five risk levels in order, then No forecast', () => {
    render(<Legend />)
    const labels = ['Low', 'Moderate', 'High', 'Severe', 'No Travel', 'No forecast']
    const items = labels.map((label) => screen.getByText(label))
    // Each label follows the previous one in the document.
    items.slice(1).forEach((item, i) => {
      expect(items[i].compareDocumentPosition(item) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    })
  })
})
