import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DataTable } from './data-table';

describe('DataTable', () => {
  let component: DataTable<unknown>;
  let fixture: ComponentFixture<DataTable<unknown>>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DataTable],
    }).compileComponents();

    fixture = TestBed.createComponent(DataTable);
    fixture.componentRef.setInput('columns', []);
    fixture.componentRef.setInput('rows', []);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('con paginación del servidor no recorta las filas y pide la página elegida', () => {
    fixture.componentRef.setInput('rows', [1, 2, 3]);
    fixture.componentRef.setInput('serverTotal', 25);
    fixture.componentRef.setInput('serverPage', 2);
    const requested: number[] = [];
    component.pageChange.subscribe((request) => requested.push(request.page));

    expect(component.pagedRows()).toEqual([1, 2, 3]);
    expect(component.totalPages()).toBe(3);
    component.goToPage(3);
    component.onSearch('jugo');
    expect(requested).toEqual([3, 1]);
  });
});
