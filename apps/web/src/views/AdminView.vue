<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import { apiRequest } from '@/services/api'
import type {
  AdminRole,
  AdminTeam,
  AdminUser,
  Farm,
  Flock,
  PoultryHouse,
  UserRole,
} from '@/types/api'

const teams = ref<AdminTeam[]>([])
const roles = ref<AdminRole[]>([])
const users = ref<AdminUser[]>([])
const farms = ref<Farm[]>([])
const houses = ref<PoultryHouse[]>([])
const flocks = ref<Flock[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)
const newTeamName = ref('')
const userForm = reactive({
  full_name: '',
  email: '',
  phone: '',
  password: '',
  team_id: '',
  role_code: 'FARM_WORKER' as UserRole,
})
const farmForm = reactive({ team_id: '', name: '', city: '', state: '' })
const houseForm = reactive({ farm_id: '', name: '', capacity: 0 })
const flockForm = reactive({
  poultry_house_id: '',
  code: '',
  placed_at: new Date().toISOString().slice(0, 10),
  initial_bird_count: 0,
})

async function loadHouses(farmId: string): Promise<void> {
  if (!farmId) {
    houses.value = []
    flockForm.poultry_house_id = ''
    return
  }
  houses.value = await apiRequest<PoultryHouse[]>(`/operations/houses?farm_id=${farmId}`)
  flockForm.poultry_house_id = houses.value[0]?.id ?? ''
}

function setStructureDefaults(): void {
  farmForm.team_id ||= teams.value[0]?.id ?? ''
  houseForm.farm_id ||= farms.value[0]?.id ?? ''
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [teamRows, roleRows, userRows, farmRows, flockRows] = await Promise.all([
      apiRequest<AdminTeam[]>('/admin/teams'),
      apiRequest<AdminRole[]>('/admin/roles'),
      apiRequest<AdminUser[]>('/admin/users'),
      apiRequest<Farm[]>('/operations/farms'),
      apiRequest<Flock[]>('/operations/flocks'),
    ])
    teams.value = teamRows
    roles.value = roleRows
    users.value = userRows
    farms.value = farmRows
    flocks.value = flockRows
    setStructureDefaults()
    await loadHouses(houseForm.farm_id)
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar a administração.'
  } finally {
    loading.value = false
  }
}

async function perform(action: () => Promise<unknown>, message: string): Promise<void> {
  saving.value = true
  error.value = null
  success.value = null
  try {
    await action()
    success.value = message
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível salvar a alteração.'
  } finally {
    saving.value = false
  }
}

async function createTeam(): Promise<void> {
  if (newTeamName.value.trim().length < 2) return
  const name = newTeamName.value.trim()
  await perform(
    () => apiRequest('/admin/teams', { method: 'POST', body: JSON.stringify({ name }) }),
    'Equipe cadastrada.',
  )
  newTeamName.value = ''
}

async function createUser(): Promise<void> {
  await perform(
    () => apiRequest('/admin/users', {
      method: 'POST',
      body: JSON.stringify({
        full_name: userForm.full_name.trim(),
        email: userForm.email.trim(),
        phone: userForm.phone.trim() || null,
        password: userForm.password,
        team_id: userForm.team_id || null,
        role_codes: [userForm.role_code],
        locale: 'pt-BR',
        timezone: 'America/Sao_Paulo',
      }),
    }),
    'Usuário cadastrado.',
  )
  Object.assign(userForm, {
    full_name: '',
    email: '',
    phone: '',
    password: '',
    team_id: '',
    role_code: 'FARM_WORKER',
  })
}

async function createFarm(): Promise<void> {
  await perform(
    () => apiRequest('/operations/farms', {
      method: 'POST',
      body: JSON.stringify({
        team_id: farmForm.team_id,
        name: farmForm.name.trim(),
        city: farmForm.city.trim() || null,
        state: farmForm.state.trim().toUpperCase() || null,
      }),
    }),
    'Granja cadastrada.',
  )
  Object.assign(farmForm, { name: '', city: '', state: '' })
}

async function createHouse(): Promise<void> {
  await perform(
    () => apiRequest('/operations/houses', {
      method: 'POST',
      body: JSON.stringify({
        farm_id: houseForm.farm_id,
        name: houseForm.name.trim(),
        capacity: houseForm.capacity > 0 ? houseForm.capacity : null,
      }),
    }),
    'Aviário cadastrado.',
  )
  Object.assign(houseForm, { name: '', capacity: 0 })
}

async function createFlock(): Promise<void> {
  await perform(
    () => apiRequest('/operations/flocks', {
      method: 'POST',
      body: JSON.stringify(flockForm),
    }),
    'Lote cadastrado.',
  )
  Object.assign(flockForm, { code: '', initial_bird_count: 0 })
}

async function toggleUser(user: AdminUser): Promise<void> {
  const action = user.active ? 'desativar' : 'reativar'
  if (!window.confirm(`Confirma ${action} o acesso de ${user.full_name}?`)) return
  saving.value = true
  error.value = null
  try {
    const result = await apiRequest<{ active: boolean }>(`/admin/users/${user.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ active: !user.active }),
    })
    user.active = result.active
    success.value = 'Acesso atualizado.'
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível atualizar o usuário.'
  } finally {
    saving.value = false
  }
}

watch(() => houseForm.farm_id, (farmId) => {
  void loadHouses(farmId).catch((caught: unknown) => {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar os aviários.'
  })
})

onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading">
      <h1>Administração</h1>
      <p>Equipes, usuários e estrutura operacional da organização autenticada. Alterações relevantes são registradas na auditoria.</p>
    </header>

    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <p v-if="success" class="success-message" role="status">{{ success }}</p>
    <p v-if="loading" role="status">Carregando...</p>

    <template v-else>
      <div class="grid grid--two">
        <article class="panel">
          <div class="panel__heading"><h2>Nova equipe</h2></div>
          <form class="form-grid" @submit.prevent="createTeam">
            <div class="field"><label for="team-name">Nome</label><input id="team-name" v-model="newTeamName" required minlength="2" maxlength="160" /></div>
            <button class="button" type="submit" :disabled="saving">Cadastrar equipe</button>
          </form>
        </article>

        <article class="panel">
          <div class="panel__heading"><h2>Novo usuário</h2></div>
          <form class="form-grid" @submit.prevent="createUser">
            <div class="field"><label for="user-name">Nome</label><input id="user-name" v-model="userForm.full_name" required minlength="2" /></div>
            <div class="field"><label for="user-email">E-mail</label><input id="user-email" v-model="userForm.email" type="email" required /></div>
            <div class="field"><label for="user-phone">Telefone</label><input id="user-phone" v-model="userForm.phone" inputmode="tel" /></div>
            <div class="field"><label for="user-password">Senha inicial</label><input id="user-password" v-model="userForm.password" type="password" required minlength="12" autocomplete="new-password" /><small>Uso local: no mínimo 12 caracteres. Credenciais de demonstração não devem ser reutilizadas.</small></div>
            <div class="field"><label for="user-team">Equipe</label><select id="user-team" v-model="userForm.team_id"><option value="">Sem equipe</option><option v-for="team in teams" :key="team.id" :value="team.id">{{ team.name }}</option></select></div>
            <div class="field"><label for="user-role">Papel</label><select id="user-role" v-model="userForm.role_code"><option v-for="role in roles" :key="role.id" :value="role.code">{{ role.name }}</option></select></div>
            <button class="button" type="submit" :disabled="saving">Cadastrar usuário</button>
          </form>
        </article>
      </div>

      <div class="grid grid--two">
        <article class="panel">
          <div class="panel__heading"><h2>Nova granja</h2></div>
          <form class="form-grid" @submit.prevent="createFarm">
            <div class="field"><label for="farm-team">Equipe</label><select id="farm-team" v-model="farmForm.team_id" required><option v-for="team in teams" :key="team.id" :value="team.id">{{ team.name }}</option></select></div>
            <div class="field"><label for="farm-name">Nome da granja</label><input id="farm-name" v-model="farmForm.name" required minlength="2" /></div>
            <div class="form-grid form-grid--two"><div class="field"><label for="farm-city">Cidade</label><input id="farm-city" v-model="farmForm.city" /></div><div class="field"><label for="farm-state">UF</label><input id="farm-state" v-model="farmForm.state" minlength="2" maxlength="2" /></div></div>
            <button class="button" type="submit" :disabled="saving || !teams.length">Cadastrar granja</button>
          </form>
        </article>

        <article class="panel">
          <div class="panel__heading"><h2>Novo aviário</h2></div>
          <form class="form-grid" @submit.prevent="createHouse">
            <div class="field"><label for="house-farm">Granja</label><select id="house-farm" v-model="houseForm.farm_id" required><option v-for="farm in farms" :key="farm.id" :value="farm.id">{{ farm.name }}</option></select></div>
            <div class="field"><label for="house-name">Nome</label><input id="house-name" v-model="houseForm.name" required minlength="2" /></div>
            <div class="field"><label for="house-capacity">Capacidade</label><input id="house-capacity" v-model.number="houseForm.capacity" type="number" min="0" /></div>
            <button class="button" type="submit" :disabled="saving || !farms.length">Cadastrar aviário</button>
          </form>
        </article>

        <article class="panel">
          <div class="panel__heading"><h2>Novo lote</h2></div>
          <form class="form-grid" @submit.prevent="createFlock">
            <div class="field"><label for="flock-house">Aviário</label><select id="flock-house" v-model="flockForm.poultry_house_id" required><option v-for="house in houses" :key="house.id" :value="house.id">{{ house.name }}</option></select></div>
            <div class="field"><label for="flock-code">Código</label><input id="flock-code" v-model="flockForm.code" required minlength="2" /></div>
            <div class="field"><label for="flock-placed">Data de alojamento</label><input id="flock-placed" v-model="flockForm.placed_at" type="date" required /></div>
            <div class="field"><label for="flock-count">Aves alojadas</label><input id="flock-count" v-model.number="flockForm.initial_bird_count" type="number" min="1" required /></div>
            <button class="button" type="submit" :disabled="saving || !houses.length">Cadastrar lote</button>
          </form>
        </article>

        <article class="panel">
          <div class="panel__heading"><h2>Estrutura ativa</h2></div>
          <p>{{ farms.length }} granja(s), {{ flocks.length }} lote(s) ativo(s).</p>
          <ul class="list">
            <li v-for="flock in flocks" :key="flock.id" class="list-item">
              <div class="list-item__header"><strong>{{ flock.farm_name }} — {{ flock.poultry_house_name }}</strong><span class="badge">{{ flock.code }}</span></div>
              <p>{{ flock.initial_bird_count.toLocaleString('pt-BR') }} aves alojadas em {{ new Date(`${flock.placed_at}T12:00:00`).toLocaleDateString('pt-BR') }}</p>
            </li>
          </ul>
        </article>
      </div>

      <article class="panel">
        <div class="panel__heading"><h2>Usuários</h2></div>
        <EmptyState v-if="users.length === 0" title="Nenhum usuário" description="A organização ainda não possui usuários cadastrados." />
        <ul v-else class="list">
          <li v-for="user in users" :key="user.id" class="list-item">
            <div class="list-item__header"><strong>{{ user.full_name }}</strong><span class="badge">{{ user.active ? 'ATIVO' : 'INATIVO' }}</span></div>
            <p>{{ user.email }}</p>
            <p><span v-for="role in user.roles" :key="role" class="badge" style="margin-right: .35rem">{{ role }}</span></p>
            <button type="button" :class="user.active ? 'button button--danger' : 'button button--secondary'" :disabled="saving" @click="toggleUser(user)">{{ user.active ? 'Desativar acesso' : 'Reativar acesso' }}</button>
          </li>
        </ul>
      </article>
    </template>
  </section>
</template>
