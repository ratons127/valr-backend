from authentications.models import UserProfile
from authentications.serializers import User, UserGetProfileSerializer
from dashboard.models import ActivityLog
from mainapp.models import Document, VaForm
from rest_framework import serializers
from payment.models import Description, SubscriptionPlan



class DocumentSerializer(serializers.Serializer):
    class Meta:
        model = Document
        fields = ['id', 'document_type', 'file']


class SubmissionSerializer(serializers.Serializer):
    class Meta:
        model = VaForm
        fields = ['id', 'status', 'extra_data', 'submission_date', 'fax_status']



class PlanDescriptionSerializer(serializers.Serializer):
    class Meta:
        model = SubscriptionPlan
        fields = ['text']


class CreateAndUpdatePlan(serializers.Serializer):
    description = PlanDescriptionSerializer(many=True, required=False)
    class Meta:
        model = SubscriptionPlan
        fields = ['name', 'amount', 'duration_type', 'price', 'description']


    def create(self, validated_data):
        description_data = validated_data.pop('description', [])
        plan = SubscriptionPlan.objects.create(**validated_data)
        for desc in description_data:
            Description.objects.create(plan=plan, **desc)
        return plan
    
    def update(self, instance, validated_data):
        description_data = validated_data.pop('description', [])
        instance.name = validated_data.get('name', instance.name)
        instance.amount = validated_data.get('amount', instance.amount)
        instance.duration_type = validated_data.get('duration_type', instance.duration_type)
        instance.price = validated_data.get('price', instance.price)
        instance.save()

        if description_data:
            instance.descriptions.all().delete()
            for desc in description_data:
                Description.objects.create(plan=instance, **desc)
        return instance
    

class ActivityLogSerializer(serializers.ModelSerializer):
    gmail = serializers.EmailField(source='user.email', read_only=True)
    name = serializers.SerializerMethodField()
    action = serializers.SerializerMethodField()
    class Meta:
        model = ActivityLog
        fields = ['user', 'action', 'action_type', 'timestamp', 'gmail', 'name']

    def get_name(self, obj):
        profile = UserProfile.objects.filter(user=obj.user).first()
        if profile:
            return profile.name 
        return obj.user.username

    def get_action(self, obj):
        action_type = getattr(obj, 'action_type', '') or ''
        action_text = getattr(obj, 'action', '') or ''

        if action_type == 'registration':
            return "Registration"
        if action_type == 'role_update':
            return "Role update"
        if action_type == 'purchase':
            return "Purchase"
        if action_type == 'form_submission':
            return "Form submission"

        return action_text or action_type or ''
        




class AdminCreateSerializer(serializers.ModelSerializer):
    name = serializers.CharField(write_only=True)
    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'role', 'password']
        read_only_fields = ['id']
        extra_kwargs = {'password': {'write_only': True}}

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        name = validated_data.pop('name', '')
        user = User(**validated_data)
        if password is not None:
            user.set_password(password)
        user.save()
        UserProfile.objects.create(user=user, name=name)
        return user