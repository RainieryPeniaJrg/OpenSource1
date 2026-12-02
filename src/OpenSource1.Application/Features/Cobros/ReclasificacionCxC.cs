/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Services.Clientes;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Cobros;

/// <summary>
/// Reclassifies the applied amount when invoice and payment froze different receivable accounts.
/// The payment account is debited and the invoice account credited; original entries remain immutable.
/// The caller owns the transaction and holds both customer movements locked.
/// </summary>
public static class ReclasificacionCxC
{
    public static AsientoContable? Construir(
        MovimientoClienteBloqueado factura, MovimientoClienteBloqueado pago, decimal importe, DateOnly fecha)
    {
        ArgumentNullException.ThrowIfNull(factura);
        ArgumentNullException.ThrowIfNull(pago);
        if (!CobroReglas.ImporteValido(importe))
        {
            throw new ArgumentOutOfRangeException(nameof(importe));
        }

        if (factura.SocioNegocioId != pago.SocioNegocioId)
        {
            throw new ArgumentException("La reclasificación requiere movimientos del mismo cliente.", nameof(pago));
        }

        if (factura.CuentaCxCId == pago.CuentaCxCId)
        {
            return null;
        }

        var descripcion = $"Reclasificación CxC {pago.NumeroDocumento} / {factura.NumeroDocumento}";
        return new AsientoContable(fecha, fecha, TipoDocumentoContable.Cobro, pago.NumeroDocumento,
            descripcion, TipoOrigenMovimiento.Cobro, $"{factura.Id}:{pago.Id}",
            [
                new LineaAsiento(pago.CuentaCxCId, importe, descripcion, pago.SocioNegocioId),
                new LineaAsiento(factura.CuentaCxCId, -importe, descripcion, factura.SocioNegocioId),
            ]);
    }
}
