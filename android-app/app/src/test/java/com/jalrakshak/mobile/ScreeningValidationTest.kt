package com.jalrakshak.mobile

import com.jalrakshak.mobile.domain.model.ChemicalParameter
import com.jalrakshak.mobile.domain.model.SampleValidator
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreeningValidationTest {

    private fun validInputs(): MutableMap<ChemicalParameter, String> = mutableMapOf(
        ChemicalParameter.PH to "7.2",
        ChemicalParameter.HARDNESS to "180",
        ChemicalParameter.SOLIDS to "18000",
        ChemicalParameter.CHLORAMINES to "7.1",
        ChemicalParameter.SULFATE to "330",
        ChemicalParameter.CONDUCTIVITY to "420",
        ChemicalParameter.ORGANIC_CARBON to "14",
        ChemicalParameter.TRIHALOMETHANES to "65",
        ChemicalParameter.TURBIDITY to "4.2",
    )

    @Test
    fun acceptsCompleteContractExample() {
        val (sample, errors) = SampleValidator.validate(validInputs(), "FIELD-104")
        assertTrue(errors.isEmpty())
        assertNotNull(sample)
        assertEquals("FIELD-104", sample!!.sampleId)
        assertEquals(7.2, sample.ph!!, 0.0001)
    }

    @Test
    fun acceptsSingleMissingNullablePh() {
        val map = validInputs().apply { put(ChemicalParameter.PH, "") }
        val (sample, errors) = SampleValidator.validate(map, "NO-PH")
        assertTrue(errors.isEmpty())
        assertNotNull(sample)
        assertNull(sample!!.ph)
    }

    @Test
    fun rejectsTwoMissingNullableFields() {
        val map = validInputs().apply {
            put(ChemicalParameter.PH, "")
            put(ChemicalParameter.SULFATE, "")
        }
        val (sample, errors) = SampleValidator.validate(map, null)
        assertNull(sample)
        assertTrue(errors.containsKey(ChemicalParameter.PH))
        assertTrue(errors.containsKey(ChemicalParameter.SULFATE))
    }

    @Test
    fun rejectsMissingRequiredField() {
        val map = validInputs().apply { put(ChemicalParameter.TURBIDITY, "") }
        val (sample, errors) = SampleValidator.validate(map, null)
        assertNull(sample)
        assertTrue(errors.containsKey(ChemicalParameter.TURBIDITY))
    }

    @Test
    fun rejectsOutOfRangePhAndNegativeValue() {
        val map = validInputs().apply {
            put(ChemicalParameter.PH, "14.5")
            put(ChemicalParameter.HARDNESS, "-10")
        }
        val (sample, errors) = SampleValidator.validate(map, null)
        assertNull(sample)
        assertTrue(errors.containsKey(ChemicalParameter.PH))
        assertTrue(errors.containsKey(ChemicalParameter.HARDNESS))
    }

    @Test
    fun rejectsNonFiniteValues() {
        val map = validInputs().apply { put(ChemicalParameter.SOLIDS, "NaN") }
        val (sample, errors) = SampleValidator.validate(map, null)
        assertNull(sample)
        assertTrue(errors.containsKey(ChemicalParameter.SOLIDS))
    }
}
