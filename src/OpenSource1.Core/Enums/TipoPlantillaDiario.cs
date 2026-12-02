/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Tipo de plantilla de diario de inventario (Fase 4). Determina qué <see cref="TipoMovimientoInventario"/>
/// admiten las líneas de los lotes que cuelgan de ella: <c>Articulo</c> admite AjustePositivo/AjusteNegativo,
/// <c>Reclasificacion</c> admite solo Transferencia. Se guarda como <c>smallint</c>.
/// </summary>
public enum TipoPlantillaDiario : short
{
    Articulo = 1,
    Reclasificacion = 2
}
