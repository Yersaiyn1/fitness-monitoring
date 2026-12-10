import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';
import { AdminUser, TrainerApplication, TrainerApplicationsService } from '../../core/services/trainer-applications.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { DatePipe } from '@angular/common';

@Component({
  selector: 'app-admin',
  imports: [RouterLink, TranslatePipe, DatePipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './admin.html',
  styleUrl: './admin.scss',
})
export class Admin {
  protected readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly api = inject(TrainerApplicationsService);
  protected readonly applications = signal<TrainerApplication[]>([]);
  protected readonly loading = signal(true);
  protected readonly busyId = signal<number | null>(null);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly users = signal<AdminUser[]>([]);
  protected readonly usersLoading = signal(false);
  protected readonly usersError = signal('');
  protected readonly usersNotice = signal('');
  protected readonly userBusyId = signal<number | null>(null);
  protected readonly userSearch = signal('');
  protected readonly roleFilter = signal('all');
  protected readonly activeFilter = signal('all');
  protected readonly editingUserId = signal<number | null>(null);
  protected readonly userForm = signal({ full_name: '', email: '', birth_date: '', password: '', is_admin: false, training_focus: '', qualification_reference: '' });
  protected readonly userFormOpen = signal(false);
  protected readonly activePanel = signal<'accounts' | 'applications'>('accounts');

  protected selectPanel(panel: 'accounts' | 'applications'): void {
    this.activePanel.set(panel);
    if (panel === 'applications' && this.applications().length === 0) void this.load();
    if (panel === 'accounts' && this.users().length === 0) void this.loadUsers();
  }

  constructor() { void this.load(); void this.loadUsers(); }

  protected async loadUsers(): Promise<void> {
    this.usersLoading.set(true); this.usersError.set('');
    try { this.users.set(await this.api.listUsers({ q: this.userSearch(), role: this.roleFilter(), active: this.activeFilter() })); }
    catch (error) { this.usersError.set(this.api.message(error, 'Could not load accounts.')); }
    finally { this.usersLoading.set(false); }
  }

  protected openCreateUser(): void {
    this.editingUserId.set(null); this.userForm.set({ full_name: '', email: '', birth_date: '', password: '', is_admin: false, training_focus: '', qualification_reference: '' }); this.userFormOpen.set(true);
  }

  protected openEditUser(user: AdminUser): void {
    this.editingUserId.set(user.user_id); this.userForm.set({ full_name: user.full_name, email: user.email, birth_date: user.birth_date ?? '', password: '', is_admin: user.is_admin, training_focus: user.training_focus ?? '', qualification_reference: user.qualification_reference ?? '' }); this.userFormOpen.set(true);
  }

  protected async saveUser(): Promise<void> {
    const form = this.userForm(); const id = this.editingUserId();
    this.usersError.set(''); this.usersNotice.set('');
    try {
      if (id === null) {
        await this.api.createUser({ full_name: form.full_name, email: form.email, birth_date: form.birth_date, password: form.password });
        this.usersNotice.set('Account created.');
      } else {
        const original = this.users().find((u) => u.user_id === id);
        if (original?.account_type === 'trainer') {
          await this.api.updateTrainer(Math.abs(id), { full_name: form.full_name, email: form.email, training_focus: form.training_focus, qualification_reference: form.qualification_reference });
        } else {
          await this.api.updateUser(id, { full_name: form.full_name, email: form.email, birth_date: form.birth_date, is_admin: form.is_admin });
        }
        this.usersNotice.set('Account updated.');
      }
      this.userFormOpen.set(false); await this.loadUsers();
    } catch (error) { this.usersError.set(this.api.message(error, 'Could not save this account.')); }
  }

  protected async toggleAdmin(user: AdminUser): Promise<void> {
    if (user.user_id === this.auth.user()?.id) return;
    this.userBusyId.set(user.user_id); this.usersError.set('');
    try {
      if (user.account_type === 'trainer') { this.usersError.set('Trainer accounts do not use the member administrator role.'); return; }
      await this.api.updateUser(user.user_id, { is_admin: !user.is_admin }); await this.loadUsers();
    }
    catch (error) { this.usersError.set(this.api.message(error, 'Could not change account role.')); }
    finally { this.userBusyId.set(null); }
  }

  protected async toggleActive(user: AdminUser): Promise<void> {
    this.userBusyId.set(user.user_id); this.usersError.set('');
    try {
      if (user.is_active) {
        if (!window.confirm(`Deactivate ${user.full_name}? Their history will be kept.`)) return;
        if (user.account_type === 'trainer') {
          await this.api.updateTrainer(Math.abs(user.user_id), { full_name: user.full_name, email: '', training_focus: user.training_focus ?? '', qualification_reference: user.qualification_reference ?? '' });
        } else await this.api.deactivateUser(user.user_id);
      } else if (user.account_type === 'trainer') {
        this.usersError.set('Trainer accounts without credentials must be provisioned again before activation.');
        return;
      } else await this.api.updateUser(user.user_id, { is_active: true });
      await this.loadUsers();
    } catch (error) { this.usersError.set(this.api.message(error, 'Could not change account status.')); }
    finally { this.userBusyId.set(null); }
  }

  protected async permanentlyDelete(user: AdminUser): Promise<void> {
    const confirmation = window.prompt(`Permanently delete ${user.full_name} (${user.email}) and their account data? This cannot be undone. Type DELETE to confirm.`);
    if (confirmation !== 'DELETE') return;
    this.userBusyId.set(user.user_id); this.usersError.set(''); this.usersNotice.set('');
    try {
      if (user.account_type === 'trainer') await this.api.deleteTrainer(Math.abs(user.user_id));
      else await this.api.permanentlyDeleteUser(user.user_id);
      this.usersNotice.set('Account and linked personal data permanently deleted.');
      this.users.update((items) => items.filter((item) => item.user_id !== user.user_id));
    } catch (error) { this.usersError.set(this.api.message(error, 'Could not permanently delete this account.')); }
    finally { this.userBusyId.set(null); }
  }

  protected async load(): Promise<void> {
    this.loading.set(true);
    this.error.set('');
    try { this.applications.set(await this.api.list()); }
    catch (error) { this.error.set(this.api.message(error, 'Could not load applications.')); }
    finally { this.loading.set(false); }
  }

  protected async approve(application: TrainerApplication): Promise<void> {
    if (!window.confirm(`Approve ${application.full_name} and create the trainer account?`)) return;
    await this.decide(application, true);
  }

  protected async reject(application: TrainerApplication): Promise<void> {
    if (!window.confirm(`Reject the application from ${application.full_name}?`)) return;
    await this.decide(application, false);
  }

  protected async download(application: TrainerApplication, doc: TrainerApplication['documents'][number]): Promise<void> {
    this.error.set('');
    try { await this.api.download(application.application_id, doc); }
    catch (error) { this.error.set(this.api.message(error, 'Could not download this document.')); }
  }

  protected async logout(): Promise<void> {
    this.auth.logout();
    await this.router.navigateByUrl('/login');
  }

  private async decide(application: TrainerApplication, approve: boolean): Promise<void> {
    this.busyId.set(application.application_id);
    this.error.set('');
    this.notice.set('');
    try {
      if (approve) {
        await this.api.approve(application.application_id);
        this.notice.set(`${application.full_name} was approved. They can now sign in as a trainer.`);
      } else {
        await this.api.reject(application.application_id, '');
        this.notice.set(`${application.full_name}'s application was rejected.`);
      }
      this.applications.update((items) => items.filter((item) => item.application_id !== application.application_id));
    } catch (error) {
      this.error.set(this.api.message(error, 'Could not update this application.'));
    } finally { this.busyId.set(null); }
  }
}
