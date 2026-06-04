<template>
  <q-page class="q-pa-lg bg-white">
    <div class="max-width-container q-mx-auto">
      <div class="row items-center justify-between q-mb-xl">
        <div>
          <h5 class="text-h5 text-weight-medium text-dark q-my-none">
            Clientes SIP Registrados (Esquema Nativo)
          </h5>
        </div>
        <q-btn
          color="blue-8"
          icon="add"
          class="q-px-md text-weight-medium text-capitalize"
          unelevated
          rounded
          @click="abrirModalCrear"
        >
          Nuevo cliente
        </q-btn>
      </div>

      <div class="row q-mb-md">
        <q-input
          v-model="filtroBusqueda"
          placeholder="Buscar por extensión, nombre o apellido..."
          outlined
          dense
          class="col-12 col-sm-4 bg-white text-dark"
          color="blue-8"
        >
          <template v-slot:append>
            <q-icon name="search" color="grey-6" />
          </template>
        </q-input>
      </div>

      <q-table
        :rows="usuarios"
        :columns="columnas"
        row-key="extension"
        :filter="filtroBusqueda"
        :loading="cargandoTabla"
        no-data-label="No hay cuentas SIP configuradas en este momento"
        loading-label="Consultando el servidor OpenLDAP..."
        class="no-shadow"
        flat
        bordered
      >
        <template v-slot:body-cell-extension="props">
          <q-td :props="props" class="text-weight-medium font-mono text-dark">
            {{ props.row.extension }}
          </q-td>
        </template>

        <template v-slot:body-cell-acciones="props">
          <q-td :props="props" class="q-gutter-sm text-center">
            <q-btn
              flat
              round
              color="grey-8"
              icon="edit"
              size="sm"
              @click="abrirModalEditar(props.row)"
            >
              <q-tooltip>Editar cliente SIP</q-tooltip>
            </q-btn>

            <q-btn
              flat
              round
              color="grey-8"
              icon="delete"
              size="sm"
              @click="confirmarEliminar(props.row)"
            >
              <q-tooltip>Eliminar cuenta SIP</q-tooltip>
            </q-btn>
          </q-td>
        </template>
      </q-table>
    </div>

    <q-dialog v-model="mostrarModal" persistent>
      <q-card
        style="width: 420px; max-width: 90vw; border-radius: 12px"
        flat
        bordered
        class="bg-white q-pa-sm"
      >
        <q-card-section class="row items-center q-pb-none">
          <div class="text-subtitle1 text-weight-bold text-dark">
            {{ editando ? 'Modificar Extensión SIP' : 'Registrar Extensión SIP' }}
          </div>
          <q-space />
          <q-btn icon="close" flat round dense v-close-popup color="grey-6" />
        </q-card-section>

        <q-card-section class="q-pa-md">
          <q-form @submit.prevent="guardarFormulario" class="q-gutter-md">
            <q-input
              v-model="form.nombre"
              label="Nombre"
              outlined
              dense
              :rules="[
                (val) => (val && val.trim().length > 0) || 'El nombre es requerido',
                (val) => /^[a-zA-ZÀ-ÿ\s]+$/.test(val) || 'Solo se permiten letras',
              ]"
            />
            <q-input
              v-model="form.apellido"
              label="Apellido"
              outlined
              dense
              :rules="[
                (val) => (val && val.trim().length > 0) || 'El apellido es requerido',
                (val) => /^[a-zA-ZÀ-ÿ\s]+$/.test(val) || 'Solo se permiten letras',
              ]"
            />

            <q-input
              v-model="form.extension"
              label="Número de extensión (sipExtension)"
              mask="####"
              hint="Formato numérico estricto de 4 dígitos"
              outlined
              dense
              :disable="editando"
              :rules="[
                (val) => (val && val.length === 4) || 'Debe ingresar exactamente 4 dígitos',
                (val) =>
                  validarExtensionUnica(val) || 'Esta extensión ya está registrada en el sistema',
              ]"
            />

            <q-input
              v-model="form.password"
              label="Contraseña SIP (sipPassword)"
              type="password"
              outlined
              dense
              :hint="editando ? 'Dejar en blanco para mantener la actual' : 'Mínimo 4 caracteres'"
              :rules="[
                (val) =>
                  editando ||
                  (val && val.length >= 4) ||
                  'La contraseña debe tener al menos 4 caracteres',
              ]"
            />

            <q-card-actions align="right" class="q-px-none q-pt-md">
              <q-btn
                label="Cancelar"
                color="grey-7"
                flat
                v-close-popup
                class="text-weight-medium no-caps"
              />
              <q-btn
                :label="editando ? 'Actualizar en OpenLDAP' : 'Guardar en OpenLDAP'"
                type="submit"
                color="blue-8"
                unelevated
                rounded
                class="text-weight-medium q-px-md no-caps"
                :loading="guardando"
              />
            </q-card-actions>
          </q-form>
        </q-card-section>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script>
import { ref, onMounted } from 'vue'
import { api } from 'boot/axios'
import { useQuasar } from 'quasar'

export default {
  name: 'IndexPage',
  setup() {
    const $q = useQuasar()
    const usuarios = ref([])
    const filtroBusqueda = ref('')
    const cargandoTabla = ref(false)
    const guardando = ref(false)
    const mostrarModal = ref(false)
    const editando = ref(false)

    const form = ref({ nombre: '', apellido: '', extension: '', password: '' })

    const columnas = [
      {
        name: 'extension',
        label: 'Extensión (sipExtension)',
        align: 'left',
        field: 'extension',
        sortable: true,
      },
      { name: 'nombre', label: 'Nombre', align: 'left', field: 'nombre', sortable: true },
      { name: 'apellido', label: 'Apellido', align: 'left', field: 'apellido', sortable: true },
      { name: 'contexto', label: 'Contexto Asterisk', align: 'left', field: 'contexto' },
      { name: 'acciones', label: 'Acciones', align: 'center' },
    ]

    const listarUsuarios = async () => {
      cargandoTabla.value = true
      try {
        const response = await api.get('/api/usuarios')
        usuarios.value = response.data
      } catch (error) {
        console.error(error)
        $q.notify({
          position: 'top',
          type: 'negative',
          icon: 'error',
          message: 'Error al obtener los clientes SIP desde OpenLDAP',
        })
      } finally {
        cargandoTabla.value = false
      }
    }

    const validarExtensionUnica = (val) => {
      if (editando.value) return true
      return !usuarios.value.some((user) => user.extension === val)
    }

    const abrirModalCrear = () => {
      editando.value = false
      form.value = { nombre: '', apellido: '', extension: '', password: '' }
      mostrarModal.value = true
    }

    const abrirModalEditar = (usuario) => {
      editando.value = true
      form.value = {
        nombre: usuario.nombre,
        apellido: usuario.apellido,
        extension: usuario.extension,
        password: '',
      }
      mostrarModal.value = true
    }

    const guardarFormulario = async () => {
      guardando.value = true
      try {
        let response
        if (editando.value) {
          response = await api.put(`/api/usuarios/${form.value.extension}`, form.value)
        } else {
          response = await api.post('/api/usuarios', form.value)
        }

        if (response.status === 200 || response.data?.status === 'success') {
          mostrarModal.value = false

          $q.notify({
            color: 'positive',
            icon: 'check_circle',
            position: 'top',
            message: editando.value
              ? 'Esquema SIP actualizado con éxito en OpenLDAP'
              : 'Cuenta nativa registrada con éxito en OpenLDAP',
          })

          await listarUsuarios()
        }
      } catch (error) {
        const msg = error.response?.data?.detail || 'Fallo interno en el servidor.'
        $q.notify({
          position: 'top',
          type: 'negative',
          icon: 'error',
          message: `Error al guardar en LDAP: ${msg}`,
        })
      } finally {
        guardando.value = false
      }
    }

    const confirmarEliminar = (usuario) => {
      $q.dialog({
        title: 'Confirmar eliminación nativa',
        message: `¿Deseas eliminar la cuenta sipAccount vinculada a la extensión ${usuario.extension}?`,
        cancel: { flat: true, color: 'grey-7', class: 'no-caps' },
        ok: { label: 'Eliminar de LDAP', color: 'blue-8', flat: true, class: 'no-caps' },
        persistent: true,
        style: 'border-radius: 12px;',
      }).onOk(async () => {
        try {
          const response = await api.delete(`/api/usuarios/${usuario.extension}`)

          if (response.status === 200 || response.data?.status === 'success') {
            $q.notify({
              color: 'positive',
              position: 'top',
              icon: 'check_circle',
              message: 'Registro eliminado correctamente',
            })
            await listarUsuarios()
          }
        } catch (error) {
          console.error(error)
          $q.notify({
            position: 'top',
            type: 'negative',
            icon: 'error',
            message: 'Error al eliminar el nodo SIP del árbol',
          })
        }
      })
    }

    onMounted(() => {
      listarUsuarios()
    })

    return {
      usuarios,
      filtroBusqueda,
      columnas,
      cargandoTabla,
      guardando,
      mostrarModal,
      editando,
      form,
      validarExtensionUnica,
      abrirModalCrear,
      abrirModalEditar,
      guardarFormulario,
      confirmarEliminar,
    }
  },
}
</script>

<style scoped>
.max-width-container {
  max-width: 1000px;
}
.font-mono {
  font-family: 'Courier New', Courier, monospace;
}
</style>
