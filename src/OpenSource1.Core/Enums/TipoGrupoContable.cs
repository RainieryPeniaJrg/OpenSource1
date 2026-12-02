/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Los cinco grupos contables "simples" (solo <c>Codigo</c>/<c>Descripcion</c>) que comparten un único mantenimiento
/// genérico (Fase 5, Task 5.3): API <c>api/grupos-contables/{tipo}</c> y una página con selector de tipo. Cada tipo tiene
/// su propia tabla. <c>GruposClienteContable</c> NO está aquí: lleva cuentas y tiene su propio mantenimiento.
/// </summary>
public enum TipoGrupoContable : short
{
    Negocio = 1,
    Producto = 2,
    IvaNegocio = 3,
    IvaProducto = 4,
    Inventario = 5
}
