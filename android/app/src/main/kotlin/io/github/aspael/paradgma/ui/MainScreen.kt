package io.github.aspael.paradgma.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.aspael.paradgma.R
import io.github.aspael.paradgma.data.Address
import io.github.aspael.paradgma.data.Language
import io.github.aspael.paradgma.data.Link
import io.github.aspael.paradgma.data.Release

@Composable
fun MainScreen(model: MainViewModel, onScan: () -> Unit, onLanguage: (Language) -> Unit) {
    val state by model.state.collectAsStateWithLifecycle()
    var removing by rememberSaveable { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .safeDrawingPadding() // barras do sistema, recorte da câmera e teclado
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Header()
        state.update?.let { UpdateCard(it, state.downloading, model::downloadUpdate) }
        if (state.sharing) {
            val text = if (state.computers.isEmpty()) R.string.share_first else R.string.share_choose
            Text(stringResource(text), color = MaterialTheme.colorScheme.onBackground)
        }
        state.computers.forEach { origin ->
            ComputerCard(
                origin = origin,
                enabled = !state.testing,
                onOpen = { model.connect(Link(origin)) },
                onRemove = { removing = origin },
            )
        }
        if (state.showForm) {
            AddressForm(
                address = model.address,
                vps = state.vps,
                enabled = !state.testing,
                focus = state.adding,
                onType = model::type,
                onConnect = model::connectTyped,
                onScan = onScan,
                onVps = model::useVps,
                onCancel = { model.add(false) }.takeIf { state.computers.isNotEmpty() },
            )
        } else {
            OutlineButton(stringResource(R.string.add), { model.add(true) }, Modifier.fillMaxWidth(), !state.testing)
        }
        if (state.testing) Testing()
        state.message?.let { ErrorCard(it) }
        LanguagePicker(onLanguage)
    }

    removing?.let { origin ->
        RemoveDialog(
            origin = origin,
            onConfirm = {
                model.remove(origin)
                removing = null
            },
            onDismiss = { removing = null },
        )
    }
}

@Composable
private fun Header() = Row(
    modifier = Modifier.padding(bottom = 16.dp),
    horizontalArrangement = Arrangement.spacedBy(12.dp),
    verticalAlignment = Alignment.CenterVertically,
) {
    Image(painterResource(R.drawable.splash), contentDescription = null, modifier = Modifier.size(40.dp))
    Text(
        stringResource(R.string.app_name),
        color = MaterialTheme.colorScheme.onBackground,
        fontSize = 22.sp,
        fontWeight = FontWeight.Bold,
    )
}

@Composable
private fun UpdateCard(release: Release, downloading: Int?, onDownload: () -> Unit) = Card {
    Title(stringResource(R.string.update_title, release.version))
    Detail(stringResource(R.string.update_text), Modifier.padding(top = 4.dp, bottom = 12.dp))
    PrimaryButton(
        text = downloading?.let { stringResource(R.string.update_progress, it) } ?: stringResource(R.string.update_button),
        onClick = onDownload,
        modifier = Modifier.fillMaxWidth(),
        enabled = downloading == null,
    )
}

@Composable
private fun ComputerCard(origin: String, enabled: Boolean, onOpen: () -> Unit, onRemove: () -> Unit) = Card {
    Title(Address.label(origin))
    Row(Modifier.padding(top = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        PrimaryButton(stringResource(R.string.connect), onOpen, Modifier.weight(1f), enabled)
        OutlineButton(stringResource(R.string.remove), onRemove, Modifier.weight(1f), enabled)
    }
}

@Composable
private fun AddressForm(
    address: String,
    vps: Boolean,
    enabled: Boolean,
    focus: Boolean,
    onType: (String) -> Unit,
    onConnect: () -> Unit,
    onScan: () -> Unit,
    onVps: (Boolean) -> Unit,
    onCancel: (() -> Unit)?,
) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    val label = stringResource(if (vps) R.string.vps_address else R.string.address)
    val requester = remember { FocusRequester() }
    val colors = MaterialTheme.colorScheme
    // Quem tocou em Adicionar vai digitar; quem veio de um QR Code ou link já tem o endereço.
    LaunchedEffect(Unit) { if (focus && address.isEmpty()) requester.requestFocus() }

    Title(label)
    OutlinedTextField(
        value = address,
        onValueChange = onType,
        modifier = Modifier
            .fillMaxWidth()
            .focusRequester(requester)
            .semantics { contentDescription = label },
        enabled = enabled,
        placeholder = { Text(stringResource(if (vps) R.string.vps_hint else R.string.address_hint)) },
        singleLine = true,
        shape = Rounded,
        keyboardOptions = KeyboardOptions(autoCorrectEnabled = false, keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
        keyboardActions = KeyboardActions(onGo = { onConnect() }),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = colors.surface,
            unfocusedContainerColor = colors.surface,
            disabledContainerColor = colors.surface,
        ),
    )
    Detail(stringResource(if (vps) R.string.vps_help else R.string.address_help), Modifier.padding(bottom = 8.dp))
    PrimaryButton(stringResource(R.string.connect), onConnect, Modifier.fillMaxWidth(), enabled)
    OutlineButton(stringResource(R.string.scan), onScan, Modifier.fillMaxWidth(), enabled)
    OutlineButton(stringResource(if (vps) R.string.vps_leave else R.string.vps_enter), { onVps(!vps) }, Modifier.fillMaxWidth(), enabled)
    if (onCancel != null) OutlineButton(stringResource(R.string.cancel), onCancel, Modifier.fillMaxWidth(), enabled)
}

/** As bandeiras no fim da tela. Trocar aqui vale também para o Paradgma que abre depois. */
@Composable
private fun LanguagePicker(onChoose: (Language) -> Unit) = Column(
    modifier = Modifier.padding(top = 16.dp),
    verticalArrangement = Arrangement.spacedBy(8.dp),
) {
    val current = stringResource(R.string.language_code)
    val colors = MaterialTheme.colorScheme
    Detail(stringResource(R.string.language))
    Row(Modifier.selectableGroup(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Language.entries.forEach { language ->
            val selected = language.code == current
            Column(
                modifier = Modifier
                    .weight(1f)
                    .clip(Rounded)
                    .background(colors.surface)
                    .border(if (selected) 2.dp else 1.dp, if (selected) colors.primary else colors.outline, Rounded)
                    .selectable(selected, role = Role.RadioButton) { if (!selected) onChoose(language) }
                    .padding(vertical = 12.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Image(
                    painterResource(language.flag),
                    contentDescription = null,
                    modifier = Modifier.size(30.dp, 21.dp).clip(RoundedCornerShape(3.dp)),
                )
                Text(
                    language.label,
                    color = if (selected) colors.primary else colors.onSurface,
                    fontSize = 14.sp,
                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
private fun Testing() = Row(
    modifier = Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
    horizontalArrangement = Arrangement.spacedBy(12.dp),
    verticalAlignment = Alignment.CenterVertically,
) {
    CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 3.dp)
    Detail(stringResource(R.string.testing))
}

@Composable
private fun ErrorCard(message: Message) = Card(
    modifier = Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Assertive },
    border = MaterialTheme.colorScheme.primary,
) {
    Title(stringResource(message.title), color = MaterialTheme.colorScheme.primary)
    Detail(stringResource(message.text), Modifier.padding(top = 4.dp), color = MaterialTheme.colorScheme.onSurface)
}

@Composable
private fun RemoveDialog(origin: String, onConfirm: () -> Unit, onDismiss: () -> Unit) = AlertDialog(
    onDismissRequest = onDismiss,
    title = { Text(stringResource(R.string.remove_title), fontSize = 20.sp) },
    text = { Text(stringResource(R.string.remove_text, Address.label(origin))) },
    confirmButton = { TextButton(onConfirm) { Text(stringResource(R.string.remove)) } },
    dismissButton = { TextButton(onDismiss) { Text(stringResource(R.string.cancel)) } },
    shape = Rounded,
)
