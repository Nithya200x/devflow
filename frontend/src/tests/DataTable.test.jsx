import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { DataTable } from '../components/Tables/DataTable';

const COLUMNS = [
  { key: 'id', label: 'ID' },
  { key: 'name', label: 'Name' },
];

const ROWS = Array.from({ length: 12 }, (_, idx) => ({
  id: idx + 1,
  name: `Service-${String(12 - idx).padStart(2, '0')}`,
}));

describe('DataTable', () => {
  it('supports search filtering, sorting, and pagination', () => {
    render(<DataTable columns={COLUMNS} data={ROWS} pageSize={5} />);

    expect(screen.getByText('Page 1 of 3')).toBeInTheDocument();
    expect(screen.getByText('Service-12')).toBeInTheDocument();

    // Next page
    fireEvent.click(screen.getByLabelText('Next page'));
    expect(screen.getByText('Page 2 of 3')).toBeInTheDocument();

    // Sort by Name ascending -> Service-01 moves to page 1
    fireEvent.click(screen.getByText('Name'));
    expect(screen.getByText('Page 1 of 3')).toBeInTheDocument();
    expect(screen.getByText('Service-01')).toBeInTheDocument();

    // Search filters down to 1 matching row
    fireEvent.change(screen.getByLabelText('Search table'), { target: { value: 'Service-07' } });
    expect(screen.getByText('Service-07')).toBeInTheDocument();
    expect(screen.getByText('1 entry')).toBeInTheDocument();
  });
});
