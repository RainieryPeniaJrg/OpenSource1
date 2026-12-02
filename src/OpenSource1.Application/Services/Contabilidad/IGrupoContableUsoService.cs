/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Services.Contabilidad;

/// <summary>
/// Guarda de uso de los grupos contables (Task 5.3): borrar un grupo usado por un producto, un socio de negocio o (Task 5.4) una
/// fila de setup contable vivos (no borrados lógicamente), o congelado en un movimiento de valor o contable (Task 5.5), se
/// rechaza con 409 (<c>grupo_contable.conflicto</c> /
/// <c>grupo_cliente_contable.conflicto</c>), sin tocar a los llamadores
/// (<c>DeleteGrupoContableCommandHandler</c>, <c>DeleteGrupoClienteContableCommandHandler</c>), igual que
/// <see cref="ICuentaContableUsoService"/>.
/// </summary>
public interface IGrupoContableUsoService
{
    /// <summary>
    /// ¿Algún producto (Producto/IvaProducto/Inventario), socio (Negocio/IvaNegocio) o setup contable vivo usa el grupo, o
    /// algún movimiento de valor/contable lo tiene congelado?
    /// </summary>
    Task<bool> EstaEnUsoAsync(TipoGrupoContable tipo, Guid grupoId, CancellationToken cancellationToken = default);

    /// <summary>¿Algún socio de negocio vivo usa el grupo contable de cliente?</summary>
    Task<bool> GrupoClienteContableEnUsoAsync(Guid grupoId, CancellationToken cancellationToken = default);
}
