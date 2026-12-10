import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { API_BASE_URL } from '../config/api.config';

export interface ApplicationDocument {
  filename: string;
  content_type: string;
  size: number;
  document_id: string;
}

export interface TrainerApplication {
  application_id: number;
  full_name: string;
  email: string;
  training_focus: string;
  qualification_reference: string;
  status: 'pending' | 'approved' | 'rejected';
  documents: ApplicationDocument[];
  submitted_at: string;
  reviewed_at: string | null;
  rejection_reason: string | null;
}

export interface AdminUser {
  user_id: number; full_name: string; email: string; birth_date: string;
  is_admin: boolean; is_active: boolean; registration_date: string | null;
  account_type?: 'member' | 'admin' | 'trainer'; training_focus?: string | null; qualification_reference?: string | null;
}

@Injectable({ providedIn: 'root' })
export class TrainerApplicationsService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  submit(data: FormData): Promise<TrainerApplication> {
    return firstValueFrom(this.http.post<TrainerApplication>(`${this.base}/trainer-applications`, data));
  }

  list(): Promise<TrainerApplication[]> {
    return firstValueFrom(this.http.get<TrainerApplication[]>(`${this.base}/admin/trainer-applications`));
  }

  listUsers(filters: { q?: string; role?: string; active?: string } = {}): Promise<AdminUser[]> {
    const params = new URLSearchParams();
    if (filters.q) params.set('q', filters.q);
    if (filters.role) params.set('role', filters.role);
    if (filters.active) params.set('active', filters.active);
    return firstValueFrom(this.http.get<AdminUser[]>(`${this.base}/admin/users?${params.toString()}`));
  }

  createUser(data: { full_name: string; email: string; birth_date: string; password: string }): Promise<AdminUser> {
    return firstValueFrom(this.http.post<AdminUser>(`${this.base}/admin/users`, data));
  }

  updateUser(id: number, data: Partial<Pick<AdminUser, 'full_name' | 'email' | 'birth_date' | 'is_admin' | 'is_active'>>): Promise<AdminUser> {
    return firstValueFrom(this.http.patch<AdminUser>(`${this.base}/admin/users/${id}`, data));
  }

  deactivateUser(id: number): Promise<{ status: string; user_id: number }> {
    return firstValueFrom(this.http.delete<{ status: string; user_id: number }>(`${this.base}/admin/users/${id}`));
  }

  permanentlyDeleteUser(id: number): Promise<void> {
    return firstValueFrom(this.http.delete<void>(`${this.base}/admin/users/${id}/permanent`));
  }

  updateTrainer(id: number, data: { full_name: string; email: string; training_focus: string; qualification_reference: string }): Promise<unknown> {
    return firstValueFrom(this.http.patch(`${this.base}/admin/trainers/${id}`, data));
  }

  deleteTrainer(id: number): Promise<void> {
    return firstValueFrom(this.http.delete<void>(`${this.base}/admin/trainers/${id}`));
  }

  approve(id: number): Promise<TrainerApplication> {
    return firstValueFrom(this.http.post<TrainerApplication>(`${this.base}/admin/trainer-applications/${id}/approve`, {}));
  }

  reject(id: number, reason: string): Promise<TrainerApplication> {
    return firstValueFrom(this.http.post<TrainerApplication>(`${this.base}/admin/trainer-applications/${id}/reject`, { reason }));
  }

  async download(applicationId: number, doc: ApplicationDocument): Promise<void> {
    const blob = await firstValueFrom(this.http.get(
      `${this.base}/admin/trainer-applications/${applicationId}/documents/${doc.document_id}`,
      { responseType: 'blob' },
    ));
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = doc.filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  message(error: unknown, fallback: string): string {
    if (error instanceof HttpErrorResponse && typeof error.error?.detail === 'string') {
      return error.error.detail;
    }
    if (error instanceof HttpErrorResponse && Array.isArray(error.error?.detail) && error.error.detail[0]?.msg) {
      return String(error.error.detail[0].msg);
    }
    if (error instanceof HttpErrorResponse && error.status === 0) {
      return 'Cannot reach the server. Make sure the backend is running.';
    }
    return fallback;
  }
}
