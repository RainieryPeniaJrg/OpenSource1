/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>Estado de un borrador de factura de venta (Fase 6). Se guarda como <c>smallint</c>.</summary>
public enum EstadoFacturaBorrador : short
{
    /// <summary>Editable: admite cambios de cabecera y de líneas.</summary>
    Abierta = 1,

    /// <summary>Liberada: no admite cambios de cabecera ni de líneas hasta reabrirse.</summary>
    Liberada = 2,

    /// <summary>Posteada (spec no-series): el borrador se conserva enlazado a su factura y es de solo lectura.</summary>
    Posteada = 3,
}
